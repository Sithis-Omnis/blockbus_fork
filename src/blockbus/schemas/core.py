from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Union, Annotated
from pydantic import BaseModel, Field, ConfigDict


class StructuredBase(BaseModel):
    """Base class for structured payloads.

    JSON field name is `schema`, but in Python we use `schema_uri` to avoid clashing
    with Pydantic internals.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    schema_uri: str = Field(alias="schema")


class StructuredUnknown(StructuredBase):
    """Fallback for non-core / extension schemas.

    Rationale
    ---------
    BlockBus is designed to be permanently graftable. The stable core must not
    hard-fail when it sees a schema it doesn't know about.

    - Core schemas are validated strictly (extra=forbid).
    - Unknown schemas are preserved (extra=allow) so they can round-trip.
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)


# --- Canonical (Message M) schemas ---

class LlmPromptRequestV1(StructuredBase):
    schema_uri: Literal["llm.prompt_request/v1"] = Field("llm.prompt_request/v1", alias="schema")
    model: str
    messages: List[Dict[str, Any]]
    temperature: Optional[float] = None
    max_output_tokens: Optional[int] = None
    response_format: Optional[Dict[str, Any]] = None
    stream: bool = False


class LlmOutputV1(StructuredBase):
    schema_uri: Literal["llm.output/v1"] = Field("llm.output/v1", alias="schema")
    text: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    finish_reason: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
    is_final: bool = True


class ToolCallV1(StructuredBase):
    schema_uri: Literal["tool.call/v1"] = Field("tool.call/v1", alias="schema")
    tool_name: str
    args: Dict[str, Any] = Field(default_factory=dict)
    timeout_ms: Optional[int] = None
    idempotency_key: Optional[str] = None


class ToolResultV1(StructuredBase):
    schema_uri: Literal["tool.result/v1"] = Field("tool.result/v1", alias="schema")
    tool_name: str
    status: Literal["ok", "partial", "failed"]
    result: Dict[str, Any] = Field(default_factory=dict)
    latency_ms: Optional[int] = None


class PolicyDecisionV1(StructuredBase):
    schema_uri: Literal["policy.decision/v1"] = Field("policy.decision/v1", alias="schema")
    decision: Literal["allowed", "blocked", "defer"]
    reasons: List[str] = Field(default_factory=list)
    must_confirm_before_act: bool = False
    defer_until: Optional[str] = None


class ClaimsPackV1(StructuredBase):
    schema_uri: Literal["epistemic.claims_pack/v1"] = Field("epistemic.claims_pack/v1", alias="schema")
    claims: List[Dict[str, Any]] = Field(default_factory=list)
    conflicts: Optional[List[Dict[str, Any]]] = None


class ModulationDeltaV1(StructuredBase):
    schema_uri: Literal["modulation.delta/v1"] = Field("modulation.delta/v1", alias="schema")
    delta: Dict[str, float] = Field(default_factory=dict)
    rationale: Optional[str] = None


class MemoryOpV1(StructuredBase):
    schema_uri: Literal["memory.op/v1"] = Field("memory.op/v1", alias="schema")
    op: Literal["write", "read", "search"]
    scope: Literal["private", "family", "project", "public"] = "private"
    query: Optional[str] = None
    items: Optional[List[Dict[str, Any]]] = None
    top_k: Optional[int] = None


class ControlSignalV1(StructuredBase):
    schema_uri: Literal["control.signal/v1"] = Field("control.signal/v1", alias="schema")
    control_type: Literal["ack", "pause", "resume", "cancel", "inhibit"]
    target_correlation_id: Optional[str] = None
    note: Optional[str] = None


class ErrorReportV1(StructuredBase):
    schema_uri: Literal["error.report/v1"] = Field("error.report/v1", alias="schema")
    error_code: str
    message: str
    retryable: bool = False
    details: Optional[Dict[str, Any]] = None


# --- View schemas (UI-friendly projections; still carried inside Message M) ---

class DataTextV1(StructuredBase):
    """A simple, UI-friendly text view.

    Notes
    -----
    This schema is intentionally small and stable. It acts as a projection
    target for transducers and sinks (output.text).
    """

    schema_uri: Literal["data.text/v1"] = Field("data.text/v1", alias="schema")
    text: str


class DataJsonV1(StructuredBase):
    """A simple, UI-friendly JSON view.

    `value` must be JSON-serializable (dict/list/str/number/bool/null).

    We keep `ok`/`error` optional for backward compatibility with
    `transduce.parse_json` which records parse success/failure.
    """

    schema_uri: Literal["data.json/v1"] = Field("data.json/v1", alias="schema")
    value: Any = None
    ok: Optional[bool] = None
    error: Optional[str] = None


# --- PVM-lite schemas (still carried inside Message M) ---

class ObsV1(StructuredBase):
    schema_uri: Literal["obs/v1"] = Field("obs/v1", alias="schema")
    source: Dict[str, Any]
    content: Dict[str, Any]
    constraints: Dict[str, Any] = Field(default_factory=dict)


class EvidV1(StructuredBase):
    schema_uri: Literal["evid/v1"] = Field("evid/v1", alias="schema")
    evidence_id: str
    origin: Dict[str, Any]
    extract: Dict[str, Any]
    method: str
    reliability_hint: Optional[float] = None


class ActProofV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    required: List[Dict[str, Any]] = Field(default_factory=list)
    provided: List[str] = Field(default_factory=list)


class ActV1(StructuredBase):
    schema_uri: Literal["act/v1"] = Field("act/v1", alias="schema")
    act_id: str
    op: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: Dict[str, Any] = Field(default_factory=dict)
    effects: List[str] = Field(default_factory=list)
    reads: List[str] = Field(default_factory=list)
    writes: List[str] = Field(default_factory=list)
    commit_rule: Literal["PROPOSED", "VERIFIED", "COMMITTED"] = "PROPOSED"
    proof: ActProofV1 = Field(default_factory=ActProofV1)


class DecisionV1(StructuredBase):
    schema_uri: Literal["decision/v1"] = Field("decision/v1", alias="schema")
    decision: str
    rationale_refs: List[str] = Field(default_factory=list)
    risk_flags: List[str] = Field(default_factory=list)


class MetricV1(StructuredBase):
    schema_uri: Literal["metric/v1"] = Field("metric/v1", alias="schema")
    metric_name: str
    value: float
    scope: str
    window: Optional[str] = None


class PerspectiveV1(StructuredBase):
    schema_uri: Literal["tom.perspective/v1"] = Field("tom.perspective/v1", alias="schema")
    perspective_id: str
    owner: Dict[str, Any]
    scope: Literal["self", "about_other", "group", "simulated"] = "self"
    beliefs: Dict[str, Any] = Field(default_factory=dict)
    goals: List[Dict[str, Any]] = Field(default_factory=list)
    constraints: List[Dict[str, Any]] = Field(default_factory=list)
    epistemic_style: Dict[str, Any] = Field(default_factory=dict)
    social_model: Dict[str, Any] = Field(default_factory=dict)
    permissions: Dict[str, Any] = Field(default_factory=dict)


StructuredPayload = Union[
        # Message M canonical
        LlmPromptRequestV1,
        LlmOutputV1,
        ToolCallV1,
        ToolResultV1,
        PolicyDecisionV1,
        ClaimsPackV1,
        ModulationDeltaV1,
        MemoryOpV1,
        ControlSignalV1,
        ErrorReportV1,
        # Views
        DataTextV1,
        DataJsonV1,
        # PVM-lite
        ObsV1,
        EvidV1,
        ActV1,
        DecisionV1,
        MetricV1,
        PerspectiveV1,
    ]


StructuredPayloadAny = Union[StructuredPayload, StructuredUnknown]

# -----------------------------------------------------------------------------
# Helpers: schema -> model
# -----------------------------------------------------------------------------

SCHEMA_MODELS = {
    "llm.prompt_request/v1": LlmPromptRequestV1,
    "llm.output/v1": LlmOutputV1,
    "tool.call/v1": ToolCallV1,
    "tool.result/v1": ToolResultV1,
    "policy.decision/v1": PolicyDecisionV1,
    "epistemic.claims_pack/v1": ClaimsPackV1,
    "modulation.delta/v1": ModulationDeltaV1,
    "memory.op/v1": MemoryOpV1,
    "control.signal/v1": ControlSignalV1,
    "error.report/v1": ErrorReportV1,
    # views
    "data.text/v1": DataTextV1,
    "data.json/v1": DataJsonV1,
    # PVM-lite
    "obs/v1": ObsV1,
    "evid/v1": EvidV1,
    "act/v1": ActV1,
    "decision/v1": DecisionV1,
    "metric/v1": MetricV1,
    "tom.perspective/v1": PerspectiveV1,
}

def make_structured(schema_uri: str, data: dict):
    """Instantiate a *core* structured payload.

    This is strict by design and will raise on unknown schema URIs.
    Use `make_structured_any(...)` if you want graftable behavior.
    """

    cls = SCHEMA_MODELS.get(schema_uri)
    if cls is None:
        raise ValueError(f"Unknown schema: {schema_uri}")
    # allow caller to pass schema redundantly
    if isinstance(data, dict) and ("schema" in data or "schema_uri" in data):
        data = dict(data)
        data.pop("schema", None)
        data.pop("schema_uri", None)
    return cls(**data)


def make_structured_any(schema_uri: str, data: dict) -> StructuredPayloadAny:
    """Instantiate a structured payload, allowing non-core extension schemas."""

    cls = SCHEMA_MODELS.get(schema_uri)
    if isinstance(data, dict) and ("schema" in data or "schema_uri" in data):
        data = dict(data)
        data.pop("schema", None)
        data.pop("schema_uri", None)

    if cls is None:
        # Keep the schema name and preserve any extra fields.
        return StructuredUnknown(schema=schema_uri, **(data or {}))
    return cls(**(data or {}))
