from __future__ import annotations

"""Optional cognitive payload schemas (`cog.*`).

These are **reference models**, not mandatory core.

Rationale
---------
BlockBus must remain permanently graftable. Different host apps will adopt different
cognitive ontologies. Still, having a tiny shared baseline helps examples, gates,
and trace interoperability.

How to use
----------
- You can emit these schemas without registration (they will round-trip via StructuredUnknown).
- If you want strict validation, register them into a SchemaRegistry:

    from blockbus.catalog import SchemaRegistry
    from blockbus.schemas.cog import register_cog_schemas

    reg = SchemaRegistry(); register_cog_schemas(reg)

"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import Field

from .core import StructuredBase


class TomProfileV1(StructuredBase):
    schema_uri: Literal["cog.tom_profile/v1"] = Field("cog.tom_profile/v1", alias="schema")

    # Who/what we model (user, agent, patient, org, etc.)
    target: str

    # Minimal ToM scaffold: hypotheses with epistemic qualifiers.
    hypotheses: List[Dict[str, Any]] = Field(default_factory=list)

    # Optional meta
    confidence: Optional[float] = None
    evidence: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)


class ReflexiveNoteV1(StructuredBase):
    schema_uri: Literal["cog.reflexive_note/v1"] = Field("cog.reflexive_note/v1", alias="schema")

    # A short reflective report: what could be wrong, what to check.
    note: str
    risks: List[str] = Field(default_factory=list)
    biases: List[str] = Field(default_factory=list)
    alternative_hypotheses: List[str] = Field(default_factory=list)


COG_SCHEMA_MODELS = {
    "cog.tom_profile/v1": TomProfileV1,
    "cog.reflexive_note/v1": ReflexiveNoteV1,
}


def register_cog_schemas(registry) -> None:
    """Register `cog.*` schemas into a SchemaRegistry (opt-in)."""
    for _uri, model in COG_SCHEMA_MODELS.items():
        registry.register(model)
