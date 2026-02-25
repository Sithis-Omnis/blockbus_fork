from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, TYPE_CHECKING

from pydantic import BaseModel, Field, ConfigDict, field_validator

from .schemas.core import StructuredBase, ModulationDeltaV1, make_structured_any
from .utils import new_id, now_iso, clamp01

if TYPE_CHECKING:  # pragma: no cover
    from .catalog import SchemaRegistry


class Sender(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["user", "agent", "tool", "system"]
    id: str


class Recipient(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["agent", "tool", "system"]
    id: str


class Meta(BaseModel):
    """Transport metadata. Always present."""

    model_config = ConfigDict(extra="forbid")
    schema_version: str = "M/1.0"
    message_id: str = Field(default_factory=new_id)
    created_at: str = Field(default_factory=now_iso)

    trace_id: str = Field(default_factory=new_id)
    scene_id: str = Field(default_factory=new_id)

    sender: Sender
    recipient: Optional[Recipient] = None

    routing: Dict[str, Any] = Field(default_factory=dict)


class Epistemic(BaseModel):
    """Epistemic status: what this message *is* (fact vs hypothesis etc.)"""

    model_config = ConfigDict(extra="forbid")
    mode: Literal[
        "observation",
        "report",
        "inference",
        "hypothesis",
        "question",
        "command",
        "evaluation",
        "plan",
        "error",
    ] = "observation"

    status: Optional[Literal["fact", "hypothesis", "plan", "value", "fiction"]] = None
    confidence: Optional[float] = None  # 0..1

    def normalized_confidence(self) -> Optional[float]:
        if self.confidence is None:
            return None
        return clamp01(float(self.confidence))


class Privacy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["private", "family", "project", "public"] = "private"
    handling: List[str] = Field(default_factory=list)
    consent_token: Optional[str] = None


class Refs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence: List[str] = Field(default_factory=list)
    acts: List[str] = Field(default_factory=list)
    artifacts: List[str] = Field(default_factory=list)


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["text", "structured", "control", "error"]
    text: Optional[str] = None

    # IMPORTANT: graftable structured payloads.
    # We accept ANY StructuredBase subclass (core + plugin-defined schemas),
    # plus wire dicts (parsed into core/unknown models).
    structured: Optional[StructuredBase] = None

    # Free-form payload field: can hold literally any JSON-like or Python object.
    # Use when you need to carry non-standard data without promoting it to a schema.
    raw: Any = None

    @field_validator("structured", mode="before")
    @classmethod
    def _parse_structured(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, StructuredBase):
            return v
        if isinstance(v, dict):
            schema = v.get("schema") or v.get("schema_uri")
            if not isinstance(schema, str) or not schema.strip():
                raise ValueError("structured payload missing 'schema'")
            data = dict(v)
            data.pop("schema", None)
            data.pop("schema_uri", None)
            return make_structured_any(str(schema), data)
        raise TypeError(f"structured must be StructuredBase|dict|None, got {type(v)}")

    @staticmethod
    def text_payload(text: str) -> "Payload":
        return Payload(kind="text", text=text)

    @staticmethod
    def structured_payload(obj: StructuredBase) -> "Payload":
        return Payload(kind="structured", structured=obj)


class Message(BaseModel):
    """Message M: the only object moving through the system."""

    model_config = ConfigDict(extra="forbid")

    meta: Meta
    epistemic: Epistemic = Field(default_factory=Epistemic)
    privacy: Privacy = Field(default_factory=Privacy)
    refs: Refs = Field(default_factory=Refs)

    payload: Payload

    modulation: Optional[ModulationDeltaV1] = None
    trace: Dict[str, Any] = Field(default_factory=dict)

    def short(self) -> str:
        base = f"{self.meta.message_id[:8]} {self.payload.kind}"
        if self.payload.kind == "text" and self.payload.text:
            return base + f" {self.payload.text[:60]!r}"
        if self.payload.kind == "structured" and self.payload.structured:
            return base + f" {self.payload.structured.schema_uri}"
        return base

    # -------------------------------------------------------------------
    # Layered serialization
    # -------------------------------------------------------------------

    def core_dict(self) -> Dict[str, Any]:
        """Return the stable *core layer* of Message M (v1).

        Core is what gates/ports/contracts should depend on:
        - meta
        - payload
        - epistemic (policy-relevant)
        - privacy (policy-relevant)

        Aliases are enabled (by_alias=True), so structured payloads export
        `schema` in JSON rather than `schema_uri`.
        """

        # IMPORTANT: serialize payload manually.
        #
        # Rationale: `Payload.structured` is typed as `StructuredBase` to accept
        # arbitrary plugin models, but Pydantic's nested serialization will
        # otherwise drop extra fields for extension schemas (e.g. `data.text/v1`).
        payload: Dict[str, Any] = {"kind": self.payload.kind}
        if self.payload.text is not None:
            payload["text"] = self.payload.text
        if self.payload.structured is not None:
            try:
                payload["structured"] = self.payload.structured.model_dump(by_alias=True, exclude_none=True)
            except Exception:
                # best-effort fallback
                payload["structured"] = {"schema": getattr(self.payload.structured, "schema_uri", "unknown")}
        if self.payload.raw is not None:
            payload["raw"] = self.payload.raw

        return {
            "meta": self.meta.model_dump(by_alias=True, exclude_none=True),
            "payload": payload,
            "epistemic": self.epistemic.model_dump(by_alias=True, exclude_none=True),
            "privacy": self.privacy.model_dump(by_alias=True, exclude_none=True),
        }

    def ext_dict(self) -> Dict[str, Any]:
        """Return the optional *extensions layer* of Message M (v1).

        Extensions may evolve and remain optional.
        """
        d: Dict[str, Any] = {}
        d["refs"] = self.refs.model_dump(by_alias=True, exclude_none=True)
        if self.modulation is not None:
            d["modulation"] = self.modulation.model_dump(by_alias=True, exclude_none=True)
        if self.trace is not None:
            d["trace"] = self.trace
        return d

    def core_json(self) -> str:
        """JSON for the stable transport core (aliases enabled: `schema`, etc.)."""
        import json

        return json.dumps(self.core_dict(), ensure_ascii=False)

    def ext_json(self) -> str:
        """JSON for the extension layer."""
        import json

        return json.dumps(self.ext_dict(), ensure_ascii=False)

    def to_wire(self) -> Dict[str, Any]:
        """Serialize as an envelope `{core, ext?}` (aliases enabled).

        Recommended for interchange/UI. Additive: callers can keep using
        `model_dump()` (flat) when they don't need layering.
        """
        out: Dict[str, Any] = {"core": self.core_dict()}
        ext = self.ext_dict()
        if ext:
            out["ext"] = ext
        return out

    @staticmethod
    def from_wire(obj: Any, *, schemas: "SchemaRegistry | None" = None) -> "Message":
        """Parse either a flat message dict or a `{core, ext}` envelope.

        Intentionally permissive for interoperability.
        """
        if isinstance(obj, Message):
            return obj
        if not isinstance(obj, dict):
            raise TypeError(f"Message.from_wire expects dict/Message, got {type(obj)}")
        if "core" in obj and isinstance(obj.get("core"), dict):
            core = dict(obj.get("core") or {})
            ext = obj.get("ext")
            if not isinstance(ext, dict):
                ext = {}
            flat = {**core, **ext}
            _upgrade_structured_in_flat(flat, schemas)
            return Message.model_validate(flat)
        flat = dict(obj)
        _upgrade_structured_in_flat(flat, schemas)
        return Message.model_validate(flat)

    def upgrade_structured(self, schemas: "SchemaRegistry") -> "Message":
        """Best-effort upgrade of a graftable structured payload.

        If this message carries a `StructuredUnknown` and a SchemaRegistry now
        knows that schema, we re-validate and replace the payload with the
        concrete model.

        This is intentionally optional: the core must remain graftable.
        """
        try:
            if self.payload.kind != "structured" or self.payload.structured is None:
                return self
            if self.payload.structured.__class__.__name__ != "StructuredUnknown":
                return self
            wire = self.payload.structured.model_dump(by_alias=True, exclude_none=True)
            upgraded = schemas.validate_or_unknown(wire)
            if upgraded.__class__.__name__ != "StructuredUnknown":
                self.payload.structured = upgraded
        except Exception:
            return self
        return self


def _upgrade_structured_in_flat(flat: Dict[str, Any], schemas: "SchemaRegistry | None") -> None:
    """In-place best-effort upgrade for flat dicts before Message validation."""
    if schemas is None:
        return
    try:
        payload = flat.get("payload")
        if not isinstance(payload, dict):
            return
        if payload.get("kind") != "structured":
            return
        structured = payload.get("structured")
        if not isinstance(structured, dict):
            return
        obj = dict(structured)
        if "schema" not in obj and "schema_uri" in obj:
            obj["schema"] = obj.get("schema_uri")
        upgraded = schemas.validate_or_unknown(obj)
        payload["structured"] = upgraded
    except Exception:
        return


# ---------------------------------------------------------------------------
# Convenience constructors (used by the Circuit/Stack layer)
# ---------------------------------------------------------------------------


def _bb_default_meta() -> Meta:
    return Meta(sender=Sender(kind="system", id="blockbus"))


def _bb_message_text(cls, text: str, **kwargs: Any) -> "Message":
    if "meta" not in kwargs:
        kwargs["meta"] = _bb_default_meta()
    return cls(payload=Payload.text_payload(str(text)), **kwargs)


def _bb_message_structured(cls, schema_uri: str, data: Dict[str, Any], **kwargs: Any) -> "Message":
    if "meta" not in kwargs:
        kwargs["meta"] = _bb_default_meta()
    return cls(payload=Payload.structured_payload(make_structured_any(schema_uri, data)), **kwargs)


# Attach as classmethods (keeps the Pydantic model clean, but provides ergonomic API)
Message.text = classmethod(_bb_message_text)  # type: ignore[attr-defined]
Message.structured = classmethod(_bb_message_structured)  # type: ignore[attr-defined]
