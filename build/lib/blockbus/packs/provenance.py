from __future__ import annotations

"""Provenance / origin metadata (v28-D1).

Goal
----
BlockBus is graftable: ops/tools/schemas/UI can come from multiple distributions
(builtins, local modules, plugin packs). For security audits and for a better UI
palette, we want to know **who provided what**.

This module provides:
- a tiny `OriginRef` value object
- helpers to build a provenance index from a loaded `Project`

Non-goals
---------
- This must NOT change runtime semantics.
- This is best-effort and must never crash the runtime.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class OriginRef:
    """Origin of a registered item.

    - dist: canonical distribution name when known (preferred identity token)
    - group: entrypoint group (e.g. "blockbus.ops") or "builtin" / "local"
    - ep_name: entrypoint name within the group (best-effort)

    All fields are strings; empty string means "unknown/unavailable".
    """

    dist: str = ""
    group: str = ""
    ep_name: str = ""

    def to_obj(self) -> Dict[str, str]:
        return {"dist": self.dist or "", "group": self.group or "", "ep_name": self.ep_name or ""}


def _canon_dist(dist: str) -> str:
    """Best-effort canonicalization of a dist token.

    Uses packs.identity when available (so allowlist/lock and provenance speak the
    same identity language). Falls back to raw token.
    """
    d = (dist or "").strip()
    if not d:
        return ""
    try:
        from .identity import build_pack_index, canonical_key

        idx = build_pack_index()
        return canonical_key(d, idx)
    except Exception:
        return d


def build_provenance_index(project: Any) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
    """Build a provenance index for a loaded Project.

    Returns mapping:
      dist -> { ops:[...], tools:[...], schemas:[...], ui:[...] }

    Each item entry carries its local key + best-effort origin (group/ep_name).

    Note: this is intended for UI + CLI inspection, not for gating/policy.
    """

    out: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}

    def _bucket(dist: str) -> Dict[str, List[Dict[str, Any]]]:
        dn = _canon_dist(dist)
        if dn not in out:
            out[dn] = {"ops": [], "tools": [], "schemas": [], "ui": []}
        return out[dn]

    # --- ops ---
    try:
        ops = project.ops.list()  # name -> OpMeta
    except Exception:
        ops = {}
    for name, meta in (ops or {}).items():
        try:
            dist = str(getattr(meta, "origin_dist", "") or "")
            group = str(getattr(meta, "origin_group", "") or "")
            epn = str(getattr(meta, "origin_ep_name", "") or "")
            _bucket(dist)["ops"].append({"name": str(name), "group": group, "ep_name": epn})
        except Exception:
            continue

    # --- tools ---
    try:
        tools = project.tools.list(include_providers=True)
    except Exception:
        tools = {}
    for tname in (tools or {}).keys():
        try:
            origin = None
            if hasattr(project.tools, "origin_for"):
                origin = project.tools.origin_for(str(tname))
            if isinstance(origin, OriginRef):
                dist = origin.dist
                group = origin.group
                epn = origin.ep_name
            elif isinstance(origin, dict):
                dist = str(origin.get("dist") or "")
                group = str(origin.get("group") or "")
                epn = str(origin.get("ep_name") or "")
            else:
                dist = ""
                group = ""
                epn = ""
            _bucket(dist)["tools"].append({"name": str(tname), "group": group, "ep_name": epn})
        except Exception:
            continue

    # --- schemas ---
    try:
        uris = project.schemas.list_uris()
    except Exception:
        uris = []
    for uri in uris or []:
        try:
            origin = None
            if hasattr(project.schemas, "origin_for"):
                origin = project.schemas.origin_for(str(uri))
            if isinstance(origin, OriginRef):
                dist = origin.dist
                group = origin.group
                epn = origin.ep_name
            elif isinstance(origin, dict):
                dist = str(origin.get("dist") or "")
                group = str(origin.get("group") or "")
                epn = str(origin.get("ep_name") or "")
            else:
                dist = ""
                group = ""
                epn = ""
            _bucket(dist)["schemas"].append({"uri": str(uri), "group": group, "ep_name": epn})
        except Exception:
            continue

    # --- UI metadata ---
    try:
        ui = project.ui
    except Exception:
        ui = None
    if ui is not None:
        try:
            items = ui.list() if hasattr(ui, "list") else {}
        except Exception:
            items = {}
        for op_name in (items or {}).keys():
            try:
                origin = None
                if hasattr(ui, "origin_for"):
                    origin = ui.origin_for(str(op_name))
                if isinstance(origin, OriginRef):
                    dist = origin.dist
                    group = origin.group
                    epn = origin.ep_name
                elif isinstance(origin, dict):
                    dist = str(origin.get("dist") or "")
                    group = str(origin.get("group") or "")
                    epn = str(origin.get("ep_name") or "")
                else:
                    dist = ""
                    group = ""
                    epn = ""
                _bucket(dist)["ui"].append({"op": str(op_name), "group": group, "ep_name": epn})
            except Exception:
                continue

    # Stable ordering for deterministic diffs.
    for _dist, b in out.items():
        b["ops"] = sorted(b["ops"], key=lambda x: x.get("name", ""))
        b["tools"] = sorted(b["tools"], key=lambda x: x.get("name", ""))
        b["schemas"] = sorted(b["schemas"], key=lambda x: x.get("uri", ""))
        b["ui"] = sorted(b["ui"], key=lambda x: x.get("op", ""))

    return dict(sorted(out.items(), key=lambda kv: kv[0]))
