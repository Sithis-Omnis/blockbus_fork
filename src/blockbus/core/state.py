from __future__ import annotations

"""Run state (mutable) and execution context (mostly immutable).

Why this module exists
----------------------
BlockBus executes graphs/circuits by mutating a shared *state* mapping.
Historically the code called that mapping "env".

The name "env" is overloaded in Python (process env vars, dotenv, etc.).
This module introduces a clearer term:

- **RunState**: mutable mapping used during a run (input/vars/assets/output/trace/...)
- **RunContext**: optional wrapper carrying the Project and runtime services

Design goals
------------
- Keep Regime 2 ergonomic: pass a plain dict or a RunState.
- Keep compatibility: older code passing `env=` still works.
- Make namespaced defaults explicit and consistent.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, Iterator, Mapping, MutableMapping, Optional


EventSink = Callable[[Dict[str, Any]], None]


_DEFAULT_NAMESPACES = (
    "input",
    "vars",
    "assets",
    "output",
    "trace",
    "memory",
    "llm",
    "_bb",  # internal runtime namespace
)


class RunState(MutableMapping[str, Any]):
    """Mutable run state.

    Behaves like a dict but ensures common namespaces exist.

    Note: this class deliberately does **not** deep-copy. It is a thin wrapper.
    """

    def __init__(self, initial: Optional[Dict[str, Any]] = None, *, ensure_namespaces: bool = True):
        self._d: Dict[str, Any] = initial if initial is not None else {}
        if ensure_namespaces:
            self.ensure()

    # --- Mapping interface ---
    def __getitem__(self, key: str) -> Any:
        return self._d[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self._d[key] = value

    def __delitem__(self, key: str) -> None:
        del self._d[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._d)

    def __len__(self) -> int:
        return len(self._d)

    # --- helpers ---
    def ensure(self) -> None:
        """Ensure common namespaces exist."""
        for k in _DEFAULT_NAMESPACES:
            if k == "_bb":
                self._d.setdefault(k, {})
            elif k == "trace":
                self._d.setdefault(k, [])
            else:
                self._d.setdefault(k, {})

    def as_dict(self) -> Dict[str, Any]:
        """Expose the underlying dict (no copy)."""
        return self._d

    @property
    def bb(self) -> Dict[str, Any]:
        self._d.setdefault("_bb", {})
        return self._d["_bb"]


@dataclass(frozen=True)
class RunContext:
    """Optional execution context wrapper."""

    project: Any
    run_id: Optional[str] = None
    event_sink: Optional[EventSink] = None

    def emit(self, event: Dict[str, Any]) -> None:
        """Emit a raw event dict (best-effort)."""
        if self.event_sink is None:
            return
        try:
            self.event_sink(event)
        except Exception:
            return

    def stream(self, event_type: str, **fields: Any) -> None:
        """Convenience hook for streaming/progress events.

        This is intentionally tiny: it standardizes `type`, `ts`, and `run_id`.
        """
        ev: Dict[str, Any] = {
            "type": str(event_type),
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        }
        if self.run_id is not None:
            ev["run_id"] = self.run_id
        ev.update(fields)
        self.emit(ev)


def unwrap_project(ctx: Any) -> Any:
    """Accept either Project or RunContext, return Project."""
    if isinstance(ctx, RunContext):
        return ctx.project
    return ctx
