"""Blockbus core (stable surface).

This package hosts the minimal, long-lived abstractions that power both:
- Regime 1 (no-code YAML circuits + CLI)
- Regime 2 (Python library / programmatic orchestration)

The current repository still contains legacy runners; the goal is to route
those frontends through a single kernel over time.
"""

from .kernel import RuntimeKernel, KernelError
from .state import RunState, RunContext

__all__ = [
    "RuntimeKernel",
    "KernelError",
    "RunState",
    "RunContext",
]
