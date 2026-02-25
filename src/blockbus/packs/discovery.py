from __future__ import annotations

"""Discover installed packs.

Primary mechanism: entrypoints group `blockbus.pack`.

We intentionally avoid complex distro->entrypoint mapping.

- The **entrypoint name** (ep.name) is treated as the default plugin id.
- In allowlist mode, projects may also allowlist by **distribution name**
  (ep.dist.name) for robustness.
"""

from typing import Any, Dict, List, Optional, Tuple

from .manifest import PackManifest


def _iter_entrypoints(group: str) -> list[Any]:
    try:
        from importlib.metadata import entry_points
    except Exception:
        return []
    try:
        eps = entry_points()
        return list(eps.select(group=group)) if hasattr(eps, "select") else list(eps.get(group, []))
    except Exception:
        return []


def discover_pack_manifests() -> Dict[str, PackManifest]:
    """Return pack manifests keyed by plugin id (entrypoint name)."""
    out: Dict[str, PackManifest] = {}
    for ep in _iter_entrypoints("blockbus.pack"):
        pid = str(getattr(ep, "name", "") or "").strip()
        if not pid:
            continue
        try:
            obj = ep.load()
            if callable(obj):
                obj = obj()
            mf = PackManifest.from_obj(obj)
            if mf is None:
                # Minimal fallback
                mf = PackManifest(package=pid)
            out[pid] = mf
        except Exception:
            continue
    return out


def discover_pack_ids() -> List[str]:
    return sorted(discover_pack_manifests().keys())


def resolve_alias(
    target: str,
    *,
    project_registry: Optional[Dict[str, str]] = None,
    manifests: Optional[Dict[str, PackManifest]] = None,
    builtin: Optional[Dict[str, str]] = None,
) -> Tuple[str, Optional[str]]:
    """Resolve an alias or package to a (pip_spec, plugin_id).

    Returns:
      (pip_spec, plugin_id)

    - If `target` matches an installed pack alias in manifests, returns its package.
    - Else if `builtin` maps target, uses that.
    - Else returns target as pip spec.

    Note: plugin_id is best-effort and may be None.
    """
    t = (target or "").strip()
    if not t:
        return "", None

    # 1) Project registry (highest precedence)
    if project_registry and t in project_registry:
        spec = str(project_registry[t]).strip()
        return spec or t, None
    mf = manifests or discover_pack_manifests()
    for pid, m in mf.items():
        if t == pid:
            return m.package or pid, pid
        if t in (m.aliases or []):
            return m.package or pid, pid
    if builtin and t in builtin:
        # Builtin alias maps to a pip spec (distribution), not to a stable pack_id.
        # Keep plugin_id unknown here; canonical identity will be resolved post-install.
        return builtin[t], None
    return t, None
