from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol

from ..message import Message


ConstraintFn = Callable[[Dict[str, Any], Message], List[str]]  # returns violations


@dataclass
class AMC:
    """Agent Minimal Contraint (AMC): abstract agent quintuplet.

    A = (S, C, U, E, P)
      S: state space (here: a dict you control)
      C: constraints (list of functions returning violations)
      U: update function (state transition)
      E: emission function (optional; may produce a message)
      P: ports (declared elsewhere; AMC stays implementation-agnostic)
    """

    agent_id: str
    state: Dict[str, Any] = field(default_factory=dict)
    constraints: List[ConstraintFn] = field(default_factory=list)

    update_fn: Optional[Callable[[Dict[str, Any], Message], Dict[str, Any]]] = None
    emit_fn: Optional[Callable[[Dict[str, Any]], Optional[Message]]] = None

    def check(self, incoming: Message) -> List[str]:
        violations: List[str] = []
        for c in self.constraints:
            violations.extend(c(self.state, incoming))
        return violations

    def update(self, incoming: Message) -> None:
        if self.update_fn is None:
            return
        self.state = self.update_fn(self.state, incoming)

    def emit(self) -> Optional[Message]:
        if self.emit_fn is None:
            return None
        return self.emit_fn(self.state)
