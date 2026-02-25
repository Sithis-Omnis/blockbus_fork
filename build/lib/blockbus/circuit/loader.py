from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

@dataclass
class CircuitSpec:
    version: int
    steps: List[Dict[str, Any]]
    uses: List[str] = field(default_factory=list)


def load_circuit(path: str | Path) -> CircuitSpec:
    """Load a Circuit DSL YAML file.

    Supported top-level keys:
    - version: int
    - uses: list[str]   # optional python modules to import (operator plugins)
    - steps: list[step]
    """
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Circuit must be a mapping")
    version = int(data.get("version", 1))
    uses = data.get("uses", [])
    if uses is None:
        uses = []
    if not isinstance(uses, list) or any(not isinstance(x, str) for x in uses):
        raise ValueError("Circuit.uses must be a list of strings")
    steps = data.get("steps", [])
    if not isinstance(steps, list):
        raise ValueError("Circuit.steps must be a list")
    return CircuitSpec(version=version, steps=steps, uses=[str(x) for x in uses])
