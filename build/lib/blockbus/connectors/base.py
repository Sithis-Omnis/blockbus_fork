from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Protocol

from ..message import Message
from ..ports import PortSpec


@dataclass
class ConnectorMeta:
    name: str
    cost_hint: float = 0.0
    notes: dict = field(default_factory=dict)


@dataclass
class ConnectorResult:
    outputs: List[Message] = field(default_factory=list)
    meta: ConnectorMeta = field(default_factory=lambda: ConnectorMeta(name="unknown"))
    soft_errors: List[Message] = field(default_factory=list)  # error.report/v1 messages


class Connector(Protocol):
    """A connector is a typed morphism between message spaces with optional state side-effects."""

    name: str
    in_port: PortSpec

    def handle(self, scene: "Scene", m: Message) -> ConnectorResult:  # noqa: F821
        ...
