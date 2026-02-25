from __future__ import annotations

"""ToolSpec helpers (Message-M native, best-effort).

This module provides a tiny decorator surface so users can drop a Python module
into their project and register tools + metadata without hardcoding a driver.

ToolSpec is represented as a structured payload compatible with
`docs/spec/tool_spec_v1.md`.

The runtime remains permissive: specs are optional.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

import inspect
import typing

from pydantic import create_model


@dataclass
class ToolMeta:
    name: str
    fn: Callable[..., Any]
    spec: Dict[str, Any]


class _GlobalTools:
    def __init__(self):
        self._tools: Dict[str, ToolMeta] = {}

    def register(self, meta: ToolMeta) -> None:
        self._tools[meta.name] = meta

    def list(self) -> Dict[str, ToolMeta]:
        return dict(self._tools)


GLOBAL_TOOLS = _GlobalTools()


def _signature_str(fn: Callable[..., Any]) -> str:
    try:
        return f"{fn.__name__}{inspect.signature(fn)}"
    except Exception:
        return f"{fn.__name__}(...)"


def _infer_json_schema_for_params(fn: Callable[..., Any], *, include: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """Infer a JSON Schema object for tool call parameters (best-effort).

    Uses Pydantic v2 create_model + model_json_schema.
    - excludes *args/**kwargs
    - includes defaults from signature when present
    - if `include` is provided, only those parameter names are included
    """
    try:
        sig = inspect.signature(fn)
        hints = typing.get_type_hints(fn)
    except Exception:
        return None

    fields: Dict[str, Any] = {}
    for name, p in sig.parameters.items():
        if name in ("self", "cls"):
            continue
        if include is not None and name not in set(include):
            continue
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        ann = hints.get(name, Any)
        default = p.default if p.default is not inspect._empty else ...
        fields[name] = (ann, default)

    try:
        M = create_model(f"ToolInputs_{fn.__name__}", **fields)
        return M.model_json_schema()
    except Exception:
        return None


def tool(
    name: str,
    *,
    summary: str = "",
    classes: Optional[List[str]] = None,
    state: Optional[Dict[str, Any]] = None,
):
    """Decorator to register a local tool + minimal ToolSpec.

    Only `name` is required. Everything else is optional and may be enriched via
    `@input_` and `@output` decorators.
    """

    def deco(fn: Callable[..., Any]):
        # Infer JSON Schemas from Python type hints (best-effort).
        inputs_schema = _infer_json_schema_for_params(fn)
        state_defaults = dict(state or {})
        state_schema = _infer_json_schema_for_params(fn, include=list(state_defaults.keys())) if state_defaults else None

        spec: Dict[str, Any] = {
            "name": str(name),
            "summary": str(summary) if summary else "",
            "classes": [str(x) for x in (classes or [])],
            "inputs": {
                "mode": "hybrid" if inputs_schema is not None else "python_types",
                "json_schema": inputs_schema,
                "python": {
                    "callable": f"{fn.__module__}:{fn.__name__}",
                    "signature": _signature_str(fn),
                },
            },
            "outputs": [],
            "state": {"defaults": state_defaults, "json_schema": state_schema},
        }
        meta = ToolMeta(name=str(name), fn=fn, spec=spec)
        # Attach for chained decorators.
        setattr(fn, "__blockbus_toolspec__", spec)
        GLOBAL_TOOLS.register(meta)
        return fn

    return deco


def input_(name: str, *, py: Any = None, schema: str = ""):
    """Annotate a tool input.

    This is optional; type hints may be used instead.
    """

    def deco(fn: Callable[..., Any]):
        spec = getattr(fn, "__blockbus_toolspec__", None)
        if isinstance(spec, dict):
            inp = spec.setdefault("inputs", {})
            hints = inp.setdefault("hints", {})
            hints[str(name)] = {"py": getattr(py, "__name__", str(py)) if py is not None else "", "schema": str(schema) if schema else ""}
            if inp.get("mode") == "python_types":
                inp["mode"] = "hybrid"
        return fn

    return deco


def output(name: str = "out", *, schema: str = "", kinds: Optional[List[str]] = None, json_string: bool = False, summary: str = ""):
    """Declare a tool output.

    `tools.call` can use this to publish a typed output message.
    """

    def deco(fn: Callable[..., Any]):
        spec = getattr(fn, "__blockbus_toolspec__", None)
        if isinstance(spec, dict):
            outs = spec.setdefault("outputs", [])
            outs.append(
                {
                    "name": str(name),
                    "schemas": [str(schema)] if schema else [],
                    "kinds": [str(x) for x in (kinds or ["structured"])],
                    "json_string": bool(json_string),
                    "summary": str(summary) if summary else "",
                }
            )
        return fn

    return deco
