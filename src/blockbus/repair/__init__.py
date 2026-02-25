"""Repair engine (gate adaptation).

This package is optional and lightweight.

Gates in BlockBus can run in a *blocking* mode (classic contracts) or in an
*adaptive* mode where the system attempts to repair/coerce a message to match
the expected port contract.
"""

from .engine import RepairEngine, RepairResult

__all__ = ["RepairEngine", "RepairResult"]
