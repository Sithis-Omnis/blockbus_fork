from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

from .agent import AMC
from ..message import Message


@dataclass
class HomeostaticReflex(AMC):
    """HR: keeps certain variables within bounds; can run without LLM."""

    bounds: Dict[str, tuple[float, float]] = field(default_factory=dict)

    def __post_init__(self):
        def _constraint(state: Dict[str, Any], incoming: Message):
            viol = []
            for k, (lo, hi) in self.bounds.items():
                v = float(state.get(k, 0.0))
                if v < lo or v > hi:
                    viol.append(f"{k} out of bounds [{lo}, {hi}] = {v}")
            return viol
        self.constraints.append(_constraint)


@dataclass
class EpistemicProbabilistic(AMC):
    """EP: maintains beliefs with uncertainty. Placeholder for Bayesian/RAG later."""
    pass


@dataclass
class NarrativeDeliberative(AMC):
    """ND: explanation/planning (often via LLM connectors)."""
    pass


@dataclass
class SocialStrategic(AMC):
    """SS: theory-of-mind, negotiation, incentives (guarded)."""
    pass
