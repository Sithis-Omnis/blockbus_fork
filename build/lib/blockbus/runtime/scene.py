from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..message import Message, Recipient, Sender
from ..utils import new_id


@dataclass
class PolicyState:
    mode: str = "normal"  # "normal" | "strict"
    max_llm_calls: int = 4
    max_tool_calls: int = 6


@dataclass
class Budgets:
    tokens: Optional[int] = None
    time_ms: Optional[int] = None
    cost: Optional[float] = None


@dataclass
class ModulationBus:
    """Small global modulation vector (neuromodulator metaphor, not biology)."""

    values: Dict[str, float] = field(default_factory=lambda: {
        "urgency": 0.0,
        "threat": 0.0,
        "novelty": 0.0,
        "conflict": 0.0,
        "uncertainty": 0.0,
        "fatigue": 0.0,
        "curiosity": 0.0,
        "cost_pressure": 0.0,
    })

    def apply_delta(self, delta: Dict[str, float]) -> None:
        for k, v in delta.items():
            self.values[k] = float(self.values.get(k, 0.0) + v)


@dataclass
class SceneState:
    policy: PolicyState = field(default_factory=PolicyState)
    budgets: Budgets = field(default_factory=Budgets)
    consent_tokens: Dict[str, str] = field(default_factory=dict)  # scope->token
    mind_models: Dict[str, Any] = field(default_factory=dict)
    working_memory: Dict[str, Any] = field(default_factory=dict)
    epistemic_registry: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Scene:
    """Execution context (PVM-lite 'Scene')."""

    trace_id: str = field(default_factory=new_id)
    scene_id: str = field(default_factory=new_id)

    state: SceneState = field(default_factory=SceneState)
    modulation: ModulationBus = field(default_factory=ModulationBus)

    trace: List[Message] = field(default_factory=list)

    default_sender: Sender = field(default_factory=lambda: Sender(kind="system", id="blockbus"))
    default_recipient: Optional[Recipient] = None

    def append(self, *messages: Message) -> None:
        self.trace.extend(messages)

    def has_consent(self, scope: str, token: Optional[str]) -> bool:
        if token is None:
            return False
        expected = self.state.consent_tokens.get(scope)
        return expected is not None and expected == token
