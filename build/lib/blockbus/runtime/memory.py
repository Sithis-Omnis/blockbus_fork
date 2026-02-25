from __future__ import annotations

"""Runtime memory interface for the PVM-lite layer.

The high-level Circuit/Stack API uses :class:`blockbus.memory.SQLiteMemory` (and friends).
The PVM-lite runtime historically used a small protocol (write/search). We keep it here,
and provide an adapter so both layers can share the same durable backend.

This file is intentionally small and stdlib-only.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Protocol

from ..memory import MemoryBackend as HighLevelMemoryBackend, SQLiteMemory


class MemoryBackend(Protocol):
    """Minimal protocol used by the PVM-lite executor."""

    def write(self, scope: str, item: Dict[str, Any]) -> str: ...
    def search(self, scope: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]: ...


@dataclass
class InMemoryBackend:
    store: Dict[str, List[Dict[str, Any]]] = field(
        default_factory=lambda: {"private": [], "family": [], "project": [], "public": []}
    )

    def write(self, scope: str, item: Dict[str, Any]) -> str:
        scope = scope or "private"
        self.store.setdefault(scope, []).append(item)
        return item.get("id") or item.get("item_id") or item.get("memory_id") or ""

    def search(self, scope: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        scope = scope or "private"
        items = self.store.get(scope, [])
        q = (query or "").lower()
        if not q:
            return items[-top_k:]
        out = []
        for it in reversed(items):
            blob = str(it).lower()
            if q in blob:
                out.append(it)
            if len(out) >= top_k:
                break
        return out


@dataclass
class SQLiteBackend:
    """Adapter around the high-level SQLiteMemory."""
    mem: HighLevelMemoryBackend

    @classmethod
    def open(cls, path: str) -> "SQLiteBackend":
        return cls(SQLiteMemory(path))

    def write(self, scope: str, item: Dict[str, Any]) -> str:
        # Best-effort: if caller provides 'text' use it, else store as JSON.
        text = item.get("text")
        data = item.get("data") if isinstance(item.get("data"), dict) else item
        kind = item.get("kind", "note")
        meta = item.get("meta") if isinstance(item.get("meta"), dict) else None
        return self.mem.add(scope, text=text, data=data if text is None else data, kind=kind, meta=meta)

    def search(self, scope: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        return self.mem.search(scope, query, k=top_k)
