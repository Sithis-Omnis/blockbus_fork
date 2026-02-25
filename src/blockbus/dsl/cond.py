from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _lit(x: Any) -> str:
    return repr(x)


@dataclass(frozen=True)
class PathExpr:
    """Represents a dotted env path, e.g. vars.db_ok or output.text.

    Rendered into the safe expression language used by blockbus.circuit.expr.safe_eval.
    """

    path: str

    def __getattr__(self, item: str) -> "PathExpr":
        if item.startswith("_"):
            raise AttributeError(item)
        return PathExpr(f"{self.path}.{item}")

    def _cmp(self, op: str, other: Any) -> "Cond":
        rhs = other.expr if isinstance(other, Cond) else _lit(other)
        return Cond(f"({self.path} {op} {rhs})")

    def __eq__(self, other: Any) -> "Cond":  # type: ignore[override]
        return self._cmp("==", other)

    def __ne__(self, other: Any) -> "Cond":  # type: ignore[override]
        return self._cmp("!=", other)

    def __lt__(self, other: Any) -> "Cond":
        return self._cmp("<", other)

    def __le__(self, other: Any) -> "Cond":
        return self._cmp("<=", other)

    def __gt__(self, other: Any) -> "Cond":
        return self._cmp(">", other)

    def __ge__(self, other: Any) -> "Cond":
        return self._cmp(">=", other)


@dataclass(frozen=True)
class Cond:
    """A boolean condition rendered as a safe expression string."""

    expr: str

    def __and__(self, other: Any) -> "Cond":
        o = other.expr if isinstance(other, Cond) else str(other)
        return Cond(f"({self.expr} and {o})")

    def __or__(self, other: Any) -> "Cond":
        o = other.expr if isinstance(other, Cond) else str(other)
        return Cond(f"({self.expr} or {o})")

    def __invert__(self) -> "Cond":
        return Cond(f"(not {self.expr})")

    def __str__(self) -> str:
        return self.expr


class _Root:
    def __init__(self, name: str):
        self._name = name

    def __getattr__(self, item: str) -> PathExpr:
        if item.startswith("_"):
            raise AttributeError(item)
        return PathExpr(f"{self._name}.{item}")


class E:
    """Expression roots for conditions.

    Example:
        from blockbus.dsl import E
        when = (E.vars.db_ok == True) & (E.vars.loop_i < 10)
    """

    input = _Root("input")
    output = _Root("output")
    memory = _Root("memory")
    vars = _Root("vars")
    llm = _Root("llm")
