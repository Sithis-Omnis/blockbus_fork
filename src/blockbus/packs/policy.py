from __future__ import annotations

"""Capabilities policy for packs (best-effort).

Goal: make capabilities in PackManifest actionable when desired, without
turning BlockBus into a sandbox.

- In *warn* mode: keep loading, but emit warnings when risky capabilities are present.
- In *strict* mode: filter allowlist tokens for packs whose capabilities intersect deny list.

This is applied during Project.__init__ before loading entrypoints.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import warnings

from .lock import load_lock


@dataclass
class CapabilityPolicy:
    mode: str = "warn"  # warn|strict
    deny: Set[str] = None  # capabilities that will be blocked in strict mode

    @staticmethod
    def from_plugins_config(plugins_d: object) -> "CapabilityPolicy":
        deny: Set[str] = set()
        mode = "warn"
        if isinstance(plugins_d, dict):
            mode = str(plugins_d.get("capabilities_mode", plugins_d.get("caps_mode", "warn")) or "warn")
            dd = plugins_d.get("deny_capabilities", plugins_d.get("caps_deny", []))
            if isinstance(dd, list):
                deny = {str(x) for x in dd if str(x).strip()}
        if deny is None:
            deny = set()
        return CapabilityPolicy(mode=mode, deny=deny)


def filter_allow_by_policy(project_root: Path, allow: List[str], *, plugins_cfg: object) -> Tuple[List[str], List[dict]]:
    """Return (filtered_allow, notes)."""

    pol = CapabilityPolicy.from_plugins_config(plugins_cfg)
    if not allow:
        return allow, []

    lock = load_lock(project_root)
    plugins = lock.get("plugins") if isinstance(lock.get("plugins"), dict) else {}

    notes: List[dict] = []
    out: List[str] = []
    for tok in allow:
        entry = plugins.get(tok) if isinstance(plugins, dict) else None
        caps = set((entry.get("capabilities") or []) if isinstance(entry, dict) else [])
        risky = caps & {"network", "filesystem", "subprocess"}
        denied = caps & (pol.deny or set())

        if risky and pol.mode == "warn":
            warnings.warn(f"Plugin '{tok}' declares capabilities {sorted(risky)}. (policy=warn)")
            notes.append({"plugin": tok, "kind": "capabilities_warn", "capabilities": sorted(risky)})
            out.append(tok)
            continue

        if denied and pol.mode == "strict":
            notes.append({"plugin": tok, "kind": "capabilities_blocked", "capabilities": sorted(denied)})
            continue

        out.append(tok)

    return out, notes
