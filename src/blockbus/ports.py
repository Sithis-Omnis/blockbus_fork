from __future__ import annotations

from dataclasses import dataclass, field
from typing import Set

from .message import Message


@dataclass(frozen=True)
class PortSpec:
    """Declaration of what a port can receive / emit."""

    name: str
    accepts_kinds: Set[str] = field(default_factory=set)
    accepts_schemas: Set[str] = field(default_factory=set)

    def accepts(self, m: Message) -> bool:
        if self.accepts_kinds and m.payload.kind not in self.accepts_kinds:
            return False
        if self.accepts_schemas:
            if m.payload.kind != "structured" or m.payload.structured is None:
                return False
            return m.payload.structured.schema_uri in self.accepts_schemas
        return True


@dataclass
class Port:
    spec: PortSpec
    description: str = ""

    def accepts(self, m: Message) -> bool:
        return self.spec.accepts(m)
