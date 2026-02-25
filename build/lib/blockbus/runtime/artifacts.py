from __future__ import annotations

"""Run artifacts: events NDJSON + graph/state JSON export.

This module is intentionally tiny and dependency-free.
It exists to make it easy to feed a future graph UI.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional
import json

from ..ir import CognitiveGraph, graph_to_dict


def _ensure_parent(p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)


@dataclass
class NdjsonEventSink:
    """Callable sink that writes one JSON object per line."""

    path: Path
    _fh: Any = None

    def __enter__(self) -> "NdjsonEventSink":
        _ensure_parent(self.path)
        self._fh = self.path.open("a", encoding="utf-8")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self._fh is not None:
                self._fh.close()
        finally:
            self._fh = None

    def __call__(self, event: Dict[str, Any]) -> None:
        if self._fh is None:
            return
        try:
            self._fh.write(json.dumps(event, ensure_ascii=False) + "\n")
            self._fh.flush()
        except Exception:
            return


def write_graph_json(graph: CognitiveGraph, path: Path) -> None:
    _ensure_parent(path)
    path.write_text(json.dumps(graph_to_dict(graph), indent=2, ensure_ascii=False), encoding="utf-8")


def write_ui_json(ui_registry: Any, path: Path) -> None:
    """Write optional UI metadata to a JSON file.

    This export is NON-NORMATIVE and safe to omit.
    """
    if ui_registry is None:
        return
    try:
        ui_registry.ensure_loaded()
    except Exception:
        return
    try:
        items = {}
        for op_name, meta in ui_registry.list().items():
            try:
                items[str(op_name)] = meta.model_dump()
            except Exception:
                continue
        _ensure_parent(path)
        path.write_text(json.dumps({"version": 1, "items": items}, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        return


def write_state_json(state: Dict[str, Any], path: Path) -> None:
    _ensure_parent(path)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def make_run_dir(project_root: Path, run_id: str) -> Path:
    d = project_root / "runs" / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_run_id() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")

def write_explain_why_json(data: Dict[str, Any], path: Path) -> None:
    """Write Explain Why analysis data to a JSON artifact.

    Schema: explain_why/v1
    """
    _ensure_parent(path)
    payload = {
        "schema": "explain_why/v1",
        "timestamp": default_run_id(),
        "data": data
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
