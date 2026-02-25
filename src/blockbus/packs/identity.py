from __future__ import annotations

"""Pack identity helpers.

BlockBus loads plugin entrypoints across multiple groups:

  - blockbus.pack   (pack manifest)
  - blockbus.ops
  - blockbus.tools
  - blockbus.schemas
  - blockbus.ui

Historically, the CLI treated the *entrypoint name* (ep.name) as the plugin id.
However, ep.name can vary across groups for the same distribution, and `pip`
specs/aliases are not stable identifiers.

This module provides a boring, stable identity:
  - Canonical key = distribution name (ep.dist.name) when available
  - Fallback = pack_id (ep.name for group blockbus.pack)

The allowlist already supports dist names (utils.entrypoint_is_allowed), so we
prefer storing dist names in plugins.allow.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from blockbus.utils import entrypoint_dist_name

from .discovery import _iter_entrypoints, discover_pack_manifests
from .manifest import PackManifest


GROUPS: List[str] = ["blockbus.pack", "blockbus.ops", "blockbus.tools", "blockbus.schemas", "blockbus.ui"]


@dataclass
class PackIndexItem:
    """Aggregate view of a distribution providing BlockBus entrypoints."""

    dist: str
    pack_ids: List[str] = field(default_factory=list)  # ep.name in group blockbus.pack
    manifests: Dict[str, PackManifest] = field(default_factory=dict)  # keyed by pack_id
    entrypoints_by_group: Dict[str, List[str]] = field(default_factory=dict)  # group -> ep.name list

    @property
    def primary_pack_id(self) -> str:
        return (sorted([x for x in (self.pack_ids or []) if x])[:1] or [""])[0]


def build_pack_index(*, include_groups: Optional[List[str]] = None) -> Dict[str, PackIndexItem]:
    """Return mapping dist_name -> PackIndexItem (best-effort)."""

    groups = include_groups or GROUPS
    dist_map: Dict[str, Dict[str, List[str]]] = {}

    for g in groups:
        for ep in _iter_entrypoints(g):
            dn = entrypoint_dist_name(ep) or ""
            if not dn:
                continue
            dist_map.setdefault(dn, {}).setdefault(g, []).append(str(getattr(ep, "name", "") or ""))

    # Manifests are keyed by pack_id (ep.name in blockbus.pack)
    mfs = discover_pack_manifests()

    out: Dict[str, PackIndexItem] = {}
    for dn, mp in dist_map.items():
        item = PackIndexItem(dist=dn)
        item.entrypoints_by_group = {g: sorted([x for x in (mp.get(g) or []) if x]) for g in mp.keys()}
        item.pack_ids = sorted([x for x in (mp.get("blockbus.pack") or []) if x])
        out[dn] = item

    pack_id_to_dist: Dict[str, str] = {}
    for dn, item in out.items():
        for pid in item.pack_ids or []:
            if pid:
                pack_id_to_dist[pid] = dn

    for pid, mf in mfs.items():
        dn = pack_id_to_dist.get(pid)
        if dn and dn in out:
            out[dn].manifests[pid] = mf
        else:
            # Fallback: treat pack_id as a standalone identity.
            if pid not in out:
                out[pid] = PackIndexItem(dist=pid, pack_ids=[pid], manifests={pid: mf}, entrypoints_by_group={"blockbus.pack": [pid]})

    return out


def canonical_key(token: str, index: Dict[str, PackIndexItem]) -> str:
    """Resolve a token (dist name or entrypoint name) to a canonical key."""

    t = (token or "").strip()
    if not t:
        return ""
    if t in index:
        return t

    for dn, item in index.items():
        if t in (item.pack_ids or []):
            return dn
        for _g, names in (item.entrypoints_by_group or {}).items():
            if t in (names or []):
                return dn

    return t


def dist_for_pack_id(pack_id: str, index: Dict[str, PackIndexItem]) -> Optional[str]:
    pid = (pack_id or "").strip()
    if not pid:
        return None
    for dn, item in index.items():
        if pid in (item.pack_ids or []):
            return dn
    return None


def get_pack_manifest(dist_name: str, index: Optional[Dict[str, PackIndexItem]] = None) -> Optional[PackManifest]:
    """Retrieve the primary manifest for a canonical distribution name."""
    idx = index or build_pack_index()
    item = idx.get(dist_name)
    if not item:
        return None
    # Prefer manifest matching the primary pack_id.
    if item.primary_pack_id and item.primary_pack_id in (item.manifests or {}):
        return item.manifests[item.primary_pack_id]
    if item.manifests:
        return next(iter(item.manifests.values()))
    return None
