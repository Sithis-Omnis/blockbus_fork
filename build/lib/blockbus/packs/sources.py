from __future__ import annotations

"""Registry sources (local files + remote URLs) with caching.

This module backs `blockbus packs registry sources ...`.

Design goals:
- simple JSON format
- explicit priority (lower = higher precedence)
- best-effort caching for remote URLs (TTL)
"""

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.request import Request, urlopen
from urllib.parse import urlparse

from .policy_config import load_plugins_policy, host_allowed


SOURCES_FILE = ".blockbus/registry_sources.json"
CACHE_DIR = ".blockbus/cache/registry_sources"


@dataclass
class RegistrySource:
    source_id: str
    uri: str
    priority: int = 100
    ttl_seconds: int = 86400


def _read_json(path: Path) -> Optional[dict]:
    try:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_sources(project_root: Path) -> List[RegistrySource]:
    """Load registry sources list from `.blockbus/registry_sources.json`."""
    p = project_root / SOURCES_FILE
    data = _read_json(p) or {}
    sources = []
    for s in (data.get("sources") or []):
        try:
            sid = str(s.get("id") or s.get("source_id") or "").strip()
            uri = str(s.get("uri") or "").strip()
            if not sid or not uri:
                continue
            pri = int(s.get("priority", 100))
            ttl = int(s.get("ttl_seconds", 86400))
            sources.append(RegistrySource(source_id=sid, uri=uri, priority=pri, ttl_seconds=ttl))
        except Exception:
            continue
    sources.sort(key=lambda x: (x.priority, x.source_id))
    return sources


def save_sources(project_root: Path, sources: List[RegistrySource]) -> None:
    p = project_root / SOURCES_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "version": 1,
        "sources": [
            {"id": s.source_id, "uri": s.uri, "priority": int(s.priority), "ttl_seconds": int(s.ttl_seconds)}
            for s in sorted(sources, key=lambda x: (x.priority, x.source_id))
        ],
    }
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def add_source(project_root: Path, source_id: str, uri: str, *, priority: int = 100, ttl_seconds: int = 86400) -> List[RegistrySource]:
    sources = load_sources(project_root)
    # replace if exists
    sources = [s for s in sources if s.source_id != source_id]
    sources.append(RegistrySource(source_id=source_id, uri=uri, priority=priority, ttl_seconds=ttl_seconds))
    sources.sort(key=lambda x: (x.priority, x.source_id))
    save_sources(project_root, sources)
    return sources


def remove_source(project_root: Path, source_id: str) -> List[RegistrySource]:
    sources = [s for s in load_sources(project_root) if s.source_id != source_id]
    save_sources(project_root, sources)
    return sources


def _cache_path(project_root: Path, source_id: str) -> Path:
    h = hashlib.sha256(source_id.encode("utf-8")).hexdigest()[:16]
    return project_root / CACHE_DIR / f"{source_id}.{h}.json"


def _is_url(uri: str) -> bool:
    return uri.startswith("http://") or uri.startswith("https://")


def refresh_source(project_root: Path, src: RegistrySource, *, force: bool = False, timeout_seconds: int = 10) -> Tuple[Optional[dict], str]:
    """Refresh a source and return (data, status)."""
    if not _is_url(src.uri):
        # file source: no fetch
        p = Path(src.uri).expanduser()
        if not p.is_absolute():
            p = (project_root / p).resolve()
        data = _read_json(p)
        return data, f"file:{p}" if data is not None else f"file-missing:{p}"

    cache_p = _cache_path(project_root, src.source_id)
    now = int(time.time())
    cached = _read_json(cache_p)
    if not force and cached and isinstance(cached, dict):
        ts = int(cached.get("_cached_at", 0) or 0)
        if ts and (now - ts) < int(src.ttl_seconds or 0):
            return cached, f"cached:{src.source_id}"

    # Policy: remote registry fetch is disabled by default (fail-closed).
    pol = load_plugins_policy(project_root)
    if not bool(pol.allow_remote_registry):
        if cached:
            return cached, f"remote-disabled-using-cache:{src.source_id}"
        return None, f"remote-disabled:{src.source_id}"

    u = urlparse(src.uri)
    scheme = (u.scheme or "").lower()
    host = (u.hostname or "").strip()

    if scheme == "http" and not bool(pol.allow_remote_registry_http):
        if cached:
            return cached, f"remote-http-disabled-using-cache:{src.source_id}"
        return None, f"remote-http-disabled:{src.source_id}"

    if host and not host_allowed(host, pol.allow_remote_registry_hosts):
        if cached:
            return cached, f"remote-host-denied-using-cache:{src.source_id}:{host}"
        return None, f"remote-host-denied:{src.source_id}:{host}"

    try:
        req = Request(src.uri, headers={"User-Agent": "blockbus/registry"})
        with urlopen(req, timeout=timeout_seconds) as r:  # nosec - user controlled URL
            raw = r.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        if isinstance(data, dict):
            data["_cached_at"] = now
        cache_p.parent.mkdir(parents=True, exist_ok=True)
        cache_p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return data, f"fetched:{src.source_id}"
    except Exception as e:
        if cached:
            return cached, f"fetch-failed-using-cache:{src.source_id}:{repr(e)}"
        return None, f"fetch-failed:{src.source_id}:{repr(e)}"


def load_source_registry(project_root: Path, src: RegistrySource) -> Tuple[Dict[str, str], str]:
    data, status = refresh_source(project_root, src, force=False)
    aliases: Dict[str, str] = {}
    if isinstance(data, dict):
        # expected schema: {version, aliases:{alias:spec}}
        a = data.get("aliases")
        if isinstance(a, dict):
            for k, v in a.items():
                kk = str(k).strip()
                vv = str(v).strip()
                if kk and vv:
                    aliases[kk] = vv
    return aliases, status


def load_combined_registry(project_root: Path) -> Dict[str, str]:
    """Merge all configured sources into one alias map.

    Precedence: lower priority wins; local `registry.json` should still override
    higher-priority sources (handled by the caller).
    """
    merged: Dict[str, str] = {}
    for src in load_sources(project_root):
        aliases, _ = load_source_registry(project_root, src)
        for a, spec in aliases.items():
            merged.setdefault(a, spec)
    return merged
