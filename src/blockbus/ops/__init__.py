"""Public API for declaring Circuit operators (plugins)."""

from .registry import op, OperatorRegistry, GLOBAL_OPS
from .spec import OpSpec

__all__ = ["op", "OperatorRegistry", "GLOBAL_OPS", "OpSpec"]

from .builtins import register_builtin_specs

__all__.append("register_builtin_specs")
