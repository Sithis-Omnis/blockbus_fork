from __future__ import annotations

"""NPM config helper (Windows-friendly).

Some environments leave a project or user `.npmrc` pointing to an internal
registry/proxy. That can break `npm install` with ECONNRESET.

BlockBus aims to let end-users run the UI without npm, but we also provide a
safe "uninstaller" for the most common internal registry config.

Safety posture:
- default is *report only*
- apply mode requires an explicit flag in the CLI
- we only modify files when we detect a known internal registry host
"""

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional


INTERNAL_HOST_PATTERNS = [
    r"packages\.applied-caas-gateway1\.internal\.api\.openai\.org",
    r"artifactory/api/npm",
]


def _looks_internal(text: str) -> bool:
    t = text.lower()
    for pat in INTERNAL_HOST_PATTERNS:
        if re.search(pat, t, flags=re.IGNORECASE):
            return True
    return False


@dataclass
class NpmrcEdit:
    path: Path
    exists: bool
    internal_detected: bool
    changed: bool
    backup_path: Optional[Path] = None
    note: str = ""


def candidate_npmrc_files(project_root: Path) -> List[Path]:
    """Return candidate .npmrc locations (project + ui + user home)."""
    xs: List[Path] = []
    xs.append(project_root / ".npmrc")
    xs.append(project_root / "ui" / ".npmrc")
    try:
        xs.append(Path.home() / ".npmrc")
    except Exception:
        pass
    # de-dupe
    out: List[Path] = []
    seen = set()
    for p in xs:
        sp = str(p.resolve()) if p.exists() else str(p)
        if sp in seen:
            continue
        seen.add(sp)
        out.append(p)
    return out


def uninstall_internal_registry(
    paths: List[Path],
    *,
    apply: bool = False,
    set_registry_npmjs: bool = True,
    backup: bool = True,
) -> List[NpmrcEdit]:
    """Report and optionally remove internal registry lines from .npmrc files."""
    edits: List[NpmrcEdit] = []
    for p in paths:
        if not p.exists() or not p.is_file():
            edits.append(NpmrcEdit(path=p, exists=False, internal_detected=False, changed=False))
            continue
        raw = p.read_text(encoding="utf-8", errors="ignore")
        internal = _looks_internal(raw)
        if not internal:
            edits.append(NpmrcEdit(path=p, exists=True, internal_detected=False, changed=False))
            continue

        # compute cleaned lines
        lines = raw.splitlines()
        kept: List[str] = []
        removed_any = False
        for ln in lines:
            lns = ln.strip()
            if not lns or lns.startswith("#") or lns.startswith(";"):
                kept.append(ln)
                continue
            if lns.lower().startswith("registry=") and _looks_internal(lns):
                removed_any = True
                continue
            # remove explicit internal host lines
            if _looks_internal(lns):
                # conservative: only remove if it's a registry/proxy style line
                if any(lns.lower().startswith(k) for k in ("registry=", "proxy=", "https-proxy=", "cafile=", "strict-ssl=")):
                    removed_any = True
                    continue
            kept.append(ln)

        if set_registry_npmjs:
            # ensure a sane registry line exists at the end
            kept.append("registry=https://registry.npmjs.org/")

        new_text = "\n".join(kept).rstrip() + "\n"
        changed = removed_any and (new_text != raw)
        edit = NpmrcEdit(path=p, exists=True, internal_detected=True, changed=changed)
        if apply and changed:
            if backup:
                ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                bak = p.with_name(p.name + f".blockbus.bak.{ts}")
                bak.write_text(raw, encoding="utf-8")
                edit.backup_path = bak
            p.write_text(new_text, encoding="utf-8")
            edit.note = "updated"
        else:
            edit.note = "would update" if changed else "detected"
        edits.append(edit)
    return edits
