from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from .identity import build_pack_index, canonical_key
LOCKFILE = ".blockbus/plugins.lock.json"


def load_lock(project_root: Path) -> Dict[str, Any]:
    p = project_root / LOCKFILE
    if not p.exists():
        return {"version": 1, "plugins": {}}
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(obj, dict):
            return {"version": 1, "plugins": {}}
        obj.setdefault("version", 1)
        obj.setdefault("plugins", {})
        return obj
    except Exception:
        return {"version": 1, "plugins": {}}


def save_lock(project_root: Path, lock: Dict[str, Any]) -> None:
    p = project_root / LOCKFILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize_lock(project_root: Path, *, index: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Rewrite lock keys to canonical dist keys when possible.

    Preserves original keys in entry['migrated_from'].
    Idempotent.
    """
    lock = load_lock(project_root)
    plugins = lock.get("plugins") if isinstance(lock.get("plugins"), dict) else {}
    index2 = index or build_pack_index()

    new_plugins: Dict[str, Any] = {}
    for old_key, entry in (plugins or {}).items():
        if not isinstance(old_key, str):
            continue
        canon = canonical_key(old_key, index2)
        if not canon:
            canon = old_key
        e = entry if isinstance(entry, dict) else {"data": entry}
        # attach metadata
        e.setdefault("id", canon)
        e.setdefault("migrated_from", [])
        if old_key != canon and old_key not in e["migrated_from"]:
            e["migrated_from"].append(old_key)

        if canon in new_plugins:
            # Merge conservatively: keep existing canonical, but remember migrated keys.
            ex = new_plugins[canon]
            try:
                ex.setdefault("migrated_from", [])
                for k in e.get("migrated_from", []) or []:
                    if k not in ex["migrated_from"]:
                        ex["migrated_from"].append(k)
            except Exception:
                pass
            continue

        new_plugins[canon] = e

    lock["plugins"] = new_plugins
    lock["version"] = max(int(lock.get("version", 1) or 1), 2)
    lock["normalized_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    save_lock(project_root, lock)
    return lock


def freeze_lock(project_root: Path) -> Dict[str, Any]:
    """Generate a fresh lockfile from installed packs (best-effort)."""

    index = build_pack_index()
    plugins: Dict[str, Any] = {}

    for dist, item in sorted(index.items(), key=lambda kv: kv[0]):
        # prefer primary manifest
        mf = None
        if item.primary_pack_id and item.primary_pack_id in (item.manifests or {}):
            mf = item.manifests[item.primary_pack_id]
        elif item.manifests:
            mf = next(iter(item.manifests.values()))

        entry: Dict[str, Any] = {
            "id": dist,
            "dist": dist,
            "pack_ids": list(item.pack_ids or []),
            "entrypoints": dict(item.entrypoints_by_group or {}),
            "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if mf is not None:
            entry["manifest"] = {"schema": "pack.manifest/v1", "data": mf.to_obj()}
            entry["capabilities"] = list(mf.capabilities or [])
            entry["aliases"] = list(mf.aliases or [])
            entry["provides"] = dict(mf.provides or {})
            entry["pip"] = str(mf.package or dist)
            entry["version"] = str(mf.version or "")

        plugins[dist] = entry

    lock = {"version": 2, "plugins": plugins}
    save_lock(project_root, lock)
    return lock
