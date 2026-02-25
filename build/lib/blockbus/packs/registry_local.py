from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from .sources import load_combined_registry


REGISTRY_FILE = ".blockbus/registry.json"


def load_registry(project_root: Path) -> Dict[str, str]:
    """Load alias registry from `.blockbus/registry.json`.

    Schema: {"version":1, "aliases": {"webtools": "blockbus-tools-web"}}
    """
    p = project_root / REGISTRY_FILE
    if not p.exists():
        return {}
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
        aliases = obj.get("aliases") if isinstance(obj, dict) else None
        return {str(k): str(v) for k, v in (aliases or {}).items() if str(k).strip() and str(v).strip()}
    except Exception:
        return {}


def load_effective_registry(project_root: Path) -> Dict[str, str]:
    """Merge registry sources + local overrides.

    Precedence:
      1) registry_sources (lowest priority wins inside sources)
      2) local `.blockbus/registry.json` overrides everything
    """
    merged = load_combined_registry(project_root)
    local = load_registry(project_root)
    merged.update(local)
    return merged


def save_registry(project_root: Path, aliases: Dict[str, str]) -> Path:
    p = project_root / REGISTRY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    obj = {"version": 1, "aliases": dict(sorted((str(k), str(v)) for k, v in aliases.items() if str(k).strip() and str(v).strip()))}
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def set_alias(project_root: Path, alias: str, spec: str) -> Path:
    reg = load_registry(project_root)
    reg[str(alias)] = str(spec)
    return save_registry(project_root, reg)


def remove_alias(project_root: Path, alias: str) -> bool:
    reg = load_registry(project_root)
    key = str(alias)
    if key not in reg:
        return False
    reg.pop(key, None)
    save_registry(project_root, reg)
    return True