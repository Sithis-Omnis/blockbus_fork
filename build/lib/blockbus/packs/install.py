from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from .discovery import discover_pack_manifests, resolve_alias
from .identity import build_pack_index, dist_for_pack_id
from .lock import load_lock, save_lock
from .registry import ALIAS_TO_PACKAGE
from .registry_local import load_effective_registry
from .policy_config import load_plugins_policy


LOCKFILE = ".blockbus/plugins.lock.json"


@dataclass
class InstallResult:
    ok: bool
    pip_spec: str
    # Canonical identity used for lock keys and allowlist (prefer dist name).
    canonical_id: str
    # Best-effort pack_id (entrypoint name in group blockbus.pack)
    pack_id: str = ""
    version: str = ""
    note: str = ""



def _is_pip_url_spec(pip_spec: str) -> bool:
    s = (pip_spec or "").strip()
    if not s:
        return False
    # PEP 508 direct reference: "name @ https://..."
    if "@" in s and "://" in s.split("@", 1)[1]:
        return True
    return s.startswith("http://") or s.startswith("https://")


def _is_pip_vcs_spec(pip_spec: str) -> bool:
    s = (pip_spec or "").strip()
    if not s:
        return False
    low = s.lower()
    return low.startswith("git+") or low.startswith("hg+") or low.startswith("svn+") or low.startswith("bzr+") or low.startswith("git@")


def _guess_dist_name(pip_spec: str) -> str:
    """Best-effort parse distribution name from a pip spec."""
    s = (pip_spec or "").strip()
    if not s:
        return ""
    for sep in ["@", "==", ">=", "<=", "~=", ">", "<", "["]:
        if sep in s:
            s = s.split(sep, 1)[0].strip()
    return s


def _read_lock(path: Path) -> Dict[str, Any]:
    # Backward compat shim (prefer packs.lock.load_lock)
    try:
        return load_lock(path.parent.parent)
    except Exception:
        if not path.exists():
            return {"version": 1, "plugins": {}}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {"version": 1, "plugins": {}}


def _write_lock(path: Path, obj: Dict[str, Any]) -> None:
    # Backward compat shim (prefer packs.lock.save_lock)
    try:
        save_lock(path.parent.parent, obj)
        return
    except Exception:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pip_install(spec: str, *, editable: bool = False) -> None:
    args = [sys.executable, "-m", "pip", "install"]
    if editable:
        args += ["-e", spec]
    else:
        args += [spec]
    subprocess.check_call(args)


def install_pack(
    project_root: Path,
    target: str,
    *,
    editable: bool = False,
    dry_run: bool = False,
    yes: bool = False,
) -> InstallResult:
    """Install a pack (pip) and update the project lockfile.

    `plugin_id` is treated as the entrypoint name (ep.name) by default.
    In allowlist mode, projects may also allowlist by distribution name
    (ep.dist.name) for robustness.
    Best-effort mapping:
      - if the alias matches a discovered manifest: use its plugin id
      - else if the alias matches builtin registry: use resolved package
      - else fallback to the resolved pip spec
    """

    manifests_pre = discover_pack_manifests()
    project_registry = load_effective_registry(project_root)
    pip_spec, pid = resolve_alias(target, project_registry=project_registry, manifests=manifests_pre, builtin=ALIAS_TO_PACKAGE)
    if not pip_spec:
        return InstallResult(ok=False, pip_spec="", canonical_id="", note="empty target")

    # Policy: disallow remote/non-index pip specs by default (fail-closed).
    pol = load_plugins_policy(project_root)
    if _is_pip_url_spec(pip_spec) and not bool(pol.allow_pip_url):
        return InstallResult(
            ok=False,
            pip_spec=pip_spec,
            canonical_id=pid or pip_spec,
            pack_id=pid or "",
            note="pip URL install disabled by policy (set [plugins].allow_pip_url=true in blockbus.toml to enable)",
        )
    if _is_pip_vcs_spec(pip_spec) and not bool(pol.allow_pip_vcs):
        return InstallResult(
            ok=False,
            pip_spec=pip_spec,
            canonical_id=pid or pip_spec,
            pack_id=pid or "",
            note="pip VCS install disabled by policy (set [plugins].allow_pip_vcs=true in blockbus.toml to enable)",
        )


    pack_id = pid or ""
    canonical_id = ""

    # Capabilities gate (best-effort): if the pack is already installed and declares risky caps, require explicit consent.
    # Pre-install capabilities gate is best-effort and may miss new installs.
    mf_pre = manifests_pre.get(pack_id) if pack_id else None
    risky = set((mf_pre.capabilities if mf_pre else []) or []) & {"network", "filesystem", "subprocess"}
    if risky and not yes and not dry_run:
        return InstallResult(ok=False, pip_spec=pip_spec, canonical_id=pack_id or pip_spec, pack_id=pack_id, note=f"requires consent for capabilities: {sorted(risky)}")

    if not dry_run:
        pip_install(pip_spec, editable=editable or (os.path.exists(pip_spec) and Path(pip_spec).is_dir()))

    manifests_post = discover_pack_manifests()
    index = build_pack_index()

    # Infer pack_id when unknown: if exactly one new pack appeared.
    if not pack_id:
        new_pids = sorted(set(manifests_post.keys()) - set(manifests_pre.keys()))
        if len(new_pids) == 1:
            pack_id = new_pids[0]

    # Canonical id: prefer dist name.
    if pack_id:
        dn = dist_for_pack_id(pack_id, index)
        canonical_id = dn or pack_id
    else:
        guess = _guess_dist_name(pip_spec)
        canonical_id = guess if guess in index else (guess or pip_spec)

    # lockfile
    lock_path = project_root / LOCKFILE
    lock = _read_lock(lock_path)
    lock.setdefault("version", 1)
    lock.setdefault("plugins", {})
    try:
        from importlib.metadata import version as dist_version

        v = dist_version(_guess_dist_name(pip_spec) or pip_spec)  # may fail if spec is not a distribution name
    except Exception:
        v = ""
    mf = manifests_post.get(pack_id) if pack_id else None
    from datetime import datetime, timezone
    entry = {
        "pip": pip_spec,
        "version": v,
        "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dist": canonical_id,
        "pack_id": pack_id,
    }
    if mf:
        entry["manifest"] = {"schema": "pack.manifest/v1", "data": mf.to_obj()}
        entry["capabilities"] = list(mf.capabilities or [])
        entry["aliases"] = list(mf.aliases or [])
        entry["provides"] = dict(mf.provides or {})
    # Write under canonical key.
    lock_plugins = lock.get("plugins") if isinstance(lock.get("plugins"), dict) else {}
    if isinstance(lock_plugins, dict):
        lock_plugins[canonical_id] = entry
        lock["plugins"] = lock_plugins
    _write_lock(lock_path, lock)

    return InstallResult(ok=True, pip_spec=pip_spec, canonical_id=canonical_id, pack_id=pack_id, version=v)
