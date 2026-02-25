from __future__ import annotations

"""Verify installed packs vs lockfile (best-effort).

This version prefers **distribution names** as canonical identifiers.
It remains backward compatible with older lockfiles and allowlists that used
entrypoint names.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from blockbus.utils import entrypoint_dist_name, entrypoint_is_allowed

from .discovery import discover_pack_manifests
from .identity import build_pack_index, canonical_key
from .lock import load_lock


@dataclass
class VerifyResult:
    ok: bool
    issues: List[Dict[str, Any]]
    lock: Dict[str, Any]
    installed: Dict[str, Any]


def verify_packs(project_root: Path, *, allow: Optional[List[str]] = None) -> VerifyResult:
    lock: Dict[str, Any] = load_lock(project_root)

    # Installed manifests keyed by pack_id (ep.name for group blockbus.pack)
    installed_mf = discover_pack_manifests()
    # Canonical index keyed by dist
    index = build_pack_index()

    issues: List[Dict[str, Any]] = []

    # Extra: entrypoint consistency checks (important in allowlist mode).
    # We treat allow entries as matching either ep.name or ep.dist.name.
    try:
        from importlib.metadata import entry_points

        eps = entry_points()
        groups = ["blockbus.pack", "blockbus.ops", "blockbus.tools", "blockbus.schemas", "blockbus.ui"]
        group_eps: Dict[str, list[Any]] = {}
        for g in groups:
            try:
                group_eps[g] = list(eps.select(group=g)) if hasattr(eps, "select") else list(eps.get(g, []))
            except Exception:
                group_eps[g] = []

        # dist_name -> group -> [ep.name]
        dist_map: Dict[str, Dict[str, List[str]]] = {}
        for g, lst in group_eps.items():
            for ep in lst or []:
                dn = entrypoint_dist_name(ep) or ""
                if not dn:
                    continue
                dist_map.setdefault(dn, {}).setdefault(g, []).append(str(getattr(ep, "name", "") or ""))

        allow_set = set(map(str, allow or []))
        allow_mode = bool(allow_set)

        # 1) Warn on inconsistent ep.name across groups for the same distribution.
        for dn, mp in sorted(dist_map.items()):
            names = set()
            for g, nms in mp.items():
                for nm in nms:
                    if nm:
                        names.add(nm)
            if len(names) > 1:
                issues.append(
                    {
                        "plugin_id": dn,
                        "kind": "entrypoint_inconsistent_names",
                        "detail": "Multiple entrypoint names across groups for the same distribution (may break ep.name-only allowlists).",
                        "dist": dn,
                        "names_by_group": {g: sorted([x for x in (mp.get(g) or []) if x]) for g in groups if mp.get(g)},
                    }
                )

        # 2) In allowlist mode: detect partial load risk when allowlist uses ep.name but other groups use different ep.name.
        if allow_mode:
            # Map allow token -> candidate dist(s)
            token_to_dists: Dict[str, List[str]] = {tok: [] for tok in allow_set}
            # token can be a dist name directly
            for tok in allow_set:
                if tok in dist_map:
                    token_to_dists[tok].append(tok)
            # token can be an entrypoint name
            for dn, mp in dist_map.items():
                for g, nms in mp.items():
                    for nm in nms:
                        if nm in allow_set and dn not in token_to_dists[nm]:
                            token_to_dists[nm].append(dn)

            for tok, dns in token_to_dists.items():
                for dn in dns:
                    mp = dist_map.get(dn) or {}
                    # If allow includes dist name, entrypoint_is_allowed will allow all eps from this dist.
                    dist_allowed = dn in allow_set
                    if dist_allowed:
                        continue
                    # Otherwise, allow might be ep.name only -> check if some groups have eps but none would be allowed.
                    for g in groups:
                        lst = group_eps.get(g) or []
                        # eps from this dist
                        dist_eps = [ep for ep in lst if entrypoint_dist_name(ep) == dn]
                        if not dist_eps:
                            continue
                        allowed_any = any(entrypoint_is_allowed(ep, allow_set) for ep in dist_eps)
                        if not allowed_any:
                            issues.append(
                                {
                                    "plugin_id": tok,
                                    "kind": "allowlist_partial_load_risk",
                                    "detail": "Allowlist token matches some entrypoints, but other groups for the same distribution will be filtered out. Consider allowlisting the distribution name or using a consistent ep.name across groups.",
                                    "allow_token": tok,
                                    "dist": dn,
                                    "group": g,
                                    "available_entrypoint_names": sorted([str(getattr(ep, "name", "") or "") for ep in dist_eps]),
                                    "suggest": {"add_allow": dn},
                                }
                            )
    except Exception:
        # Never break verify on metadata issues.
        pass

    # Determine canonical target set (dist keys)
    locked_plugins = (lock.get("plugins") or {}) if isinstance(lock, dict) else {}

    installed_dists = sorted(index.keys())
    if allow and len(allow) > 0:
        allow_dists = sorted({canonical_key(str(x), index) for x in allow if str(x).strip()})
        target_dists = allow_dists
    else:
        target_dists = installed_dists

    # Build installed manifest view keyed by dist (best-effort: primary_pack_id manifest)
    installed_by_dist: Dict[str, Any] = {}
    for dist, item in index.items():
        mf = None
        pid = item.primary_pack_id
        if pid and pid in installed_mf:
            mf = installed_mf.get(pid)
        elif item.manifests:
            # already attached by build_pack_index
            mf = next(iter(item.manifests.values()))
        if mf is not None:
            installed_by_dist[dist] = mf

    for dist in target_dists:
        mf = installed_by_dist.get(dist)
        lp = locked_plugins.get(dist) if isinstance(locked_plugins, dict) else None

        if mf is None:
            issues.append({"plugin_id": dist, "kind": "missing", "detail": "Not discovered via manifests (by dist)"})
            continue
        if lp is None:
            issues.append({"plugin_id": dist, "kind": "unlocked", "detail": "No lockfile entry (canonical dist key)"})
            continue

        inst_ver = str(getattr(mf, "version", "") or "")
        lock_ver = str((lp.get("version") if isinstance(lp, dict) else "") or "")
        if inst_ver and lock_ver and inst_ver != lock_ver:
            issues.append({"plugin_id": dist, "kind": "version_drift", "installed": inst_ver, "locked": lock_ver})

        inst_caps = sorted([str(x) for x in (getattr(mf, "capabilities", []) or [])])
        lock_caps = sorted([str(x) for x in ((lp.get("capabilities") if isinstance(lp, dict) else []) or [])])
        if inst_caps != lock_caps:
            issues.append({"plugin_id": dist, "kind": "capabilities_drift", "installed": inst_caps, "locked": lock_caps})

    # Stale lock entries (canonical)
    if isinstance(locked_plugins, dict):
        for dist in sorted(locked_plugins.keys()):
            if dist not in installed_by_dist:
                issues.append({"plugin_id": dist, "kind": "stale_lock", "detail": "Locked but not discovered (canonical dist key)"})

    ok = len([i for i in issues if i.get("kind") not in ("unlocked",)]) == 0
    return VerifyResult(ok=ok, issues=issues, lock=lock, installed={k: v.to_obj() for k, v in installed_mf.items()})