"""Code-first DSL (Regime 2) for building BlockBus graphs."""

from .builder import Builder, NodeRef
from .cond import E, Cond, PathExpr

__all__ = ["Builder", "NodeRef", "E", "Cond", "PathExpr"]
