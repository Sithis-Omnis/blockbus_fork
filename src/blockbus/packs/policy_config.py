from __future__ import annotations

"""Lightweight plugin/packs policy config (fail-closed defaults).

We intentionally keep this separate from the core ProjectConfig dataclasses:
- packs tooling is optional
- policy surface can evolve independently

Source of truth: <project_root>/blockbus.toml

Example:

    [plugins]
    allow_remote_registry = true
    allow_remote_registry_hosts = ["example.com", "registry.mycorp.local"]
    allow_remote_registry_http = false
    allow_pip_url = false
    allow_pip_vcs = true

Defaults are strict (false) to avoid accidental network/supply-chain surprises.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List


@dataclass
class PluginsPolicy:
    # Remote registry sources (packs registry sources add ... https://...)
    allow_remote_registry: bool = False
    allow_remote_registry_http: bool = False
    allow_remote_registry_hosts: List[str] = field(default_factory=list)

    # Installing packs from non-index pip specs
    allow_pip_url: bool = False
    allow_pip_vcs: bool = False


def load_plugins_policy(project_root: Path) -> PluginsPolicy:
    cfg = project_root / "blockbus.toml"
    if not cfg.exists():
        return PluginsPolicy()

    try:
        import tomllib  # py3.11+
    except Exception:  # pragma: no cover
        try:
            import tomli as tomllib  # type: ignore
        except Exception:
            return PluginsPolicy()

    try:
        data = tomllib.loads(cfg.read_text(encoding="utf-8"))
    except Exception:
        return PluginsPolicy()

    plugins = data.get("plugins") if isinstance(data, dict) else None
    if not isinstance(plugins, dict):
        return PluginsPolicy()

    pol = PluginsPolicy()

    def _bool(k: str, default: bool = False) -> bool:
        v = plugins.get(k, default)
        return bool(v)

    def _list(k: str) -> List[str]:
        v = plugins.get(k, [])
        if v is None:
            return []
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        return []

    pol.allow_remote_registry = _bool("allow_remote_registry", False)
    pol.allow_remote_registry_http = _bool("allow_remote_registry_http", False)
    pol.allow_remote_registry_hosts = _list("allow_remote_registry_hosts")

    pol.allow_pip_url = _bool("allow_pip_url", False)
    pol.allow_pip_vcs = _bool("allow_pip_vcs", False)

    return pol


def host_allowed(host: str, allowed: List[str]) -> bool:
    """Return True if host matches allowlist (exact or subdomain)."""
    h = (host or "").lower().strip().rstrip(".")
    if not allowed:
        return True
    for a in allowed:
        aa = (a or "").lower().strip().rstrip(".")
        if not aa:
            continue
        if h == aa or h.endswith("." + aa):
            return True
    return False
