from __future__ import annotations

"""Operator specifications (ports + I/O schemas).

This module exists for one practical reason:
- make custom operators *discoverable* and *safe-ish* to call from YAML.

We do **not** require users to write specs by hand.
If they annotate the operator signature, BlockBus can infer:
- an input schema (JSON Schema)
- an output schema (JSON Schema)
- optional strict validation

This enables:
- preflight validation (soft or strict)
- auto-generated docs
- editor autocomplete (via generated JSON Schema)

Design note
-----------
We intentionally keep the spec small and JSON-serializable.
Runtime-only objects (TypeAdapter) are stored in OpMeta (registry.py).
"""

from dataclasses import dataclass
import inspect
from typing import Any, Dict, List, Literal, Optional, Tuple, get_type_hints

from pydantic import BaseModel, Field, TypeAdapter


JSONSchema = Dict[str, Any]


class OpPort(BaseModel):
    """Message-level port contract (schema URIs + kinds).

    This is used by gates (e.g., `type: port_contract`) to validate that a
    message produced by an op can be accepted by the next op.

    Notes
    -----
    - `kinds` refers to `Message.payload.kind` values.
    - `schemas` refers to structured payload schema URIs (`tool.call/v1`, etc.).
    - Empty lists mean "accept anything".
    """

    name: str
    direction: Literal["in", "out"]
    kinds: List[str] = Field(default_factory=list)
    schemas: List[str] = Field(default_factory=list)
    summary: str = ""


class OpSpec(BaseModel):
    """Portable operator contract.

    - `inputs_schema` / `outputs_schema` are JSON Schema fragments.
    - `strict` controls whether validation is strict (no coercion).
    - `inferred` is True when auto-generated from type hints.

    Ports v1
    --------
    `in_ports` / `out_ports` define optional message-level contracts
    (kinds + schema URIs) usable by gates.

    The runner may validate inputs/outputs if adapters are available.
    """

    name: str
    summary: str = ""
    inputs_schema: JSONSchema = Field(default_factory=dict)
    outputs_schema: JSONSchema = Field(default_factory=dict)

    in_ports: Dict[str, OpPort] = Field(default_factory=dict)
    out_ports: Dict[str, OpPort] = Field(default_factory=dict)

    strict: bool = False
    inferred: bool = True


@dataclass
class InferredAdapters:
    input_type: Any
    output_type: Any
    input_adapter: TypeAdapter
    output_adapter: TypeAdapter
    input_schema: JSONSchema
    output_schema: JSONSchema


def _default_inputs_type() -> Any:
    return Dict[str, Any]


def _default_outputs_type() -> Any:
    return Dict[str, Any]


def infer_spec_from_callable(name: str, fn: Any) -> Tuple[OpSpec, InferredAdapters]:
    """Infer an OpSpec from a Python callable.

    Convention:
    - first positional parameter is the operator params (dict or a typed model)
    - subsequent parameters (if present) may be env and ctx (ignored for schema)

    If no useful annotations exist, we fall back to `Dict[str, Any]`.
    """

    hints = {}
    try:
        hints = get_type_hints(fn)
    except Exception:
        hints = {}

    sig = None
    try:
        sig = inspect.signature(fn)
    except Exception:
        sig = None

    in_t = _default_inputs_type()
    if sig is not None:
        params = list(sig.parameters.values())
        if params:
            p0 = params[0]
            in_t = hints.get(p0.name, in_t)

    out_t = hints.get("return", _default_outputs_type())

    # Build adapters. If they fail, degrade to Dict[str, Any].
    try:
        in_adapter = TypeAdapter(in_t)
        in_schema = in_adapter.json_schema()
    except Exception:
        in_t = _default_inputs_type()
        in_adapter = TypeAdapter(in_t)
        in_schema = in_adapter.json_schema()

    try:
        out_adapter = TypeAdapter(out_t)
        out_schema = out_adapter.json_schema()
    except Exception:
        out_t = _default_outputs_type()
        out_adapter = TypeAdapter(out_t)
        out_schema = out_adapter.json_schema()

    doc = (fn.__doc__ or "").strip()
    spec = OpSpec(
        name=name,
        summary=doc.splitlines()[0].strip() if doc else "",
        inputs_schema=in_schema,
        outputs_schema=out_schema,
        strict=False,
        inferred=True,
    )

    return spec, InferredAdapters(
        input_type=in_t,
        output_type=out_t,
        input_adapter=in_adapter,
        output_adapter=out_adapter,
        input_schema=in_schema,
        output_schema=out_schema,
    )
