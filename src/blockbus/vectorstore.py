from __future__ import annotations

"""Local-first vector store + embedding interfaces.

Why this module exists
----------------------
BlockBus needs *optional* semantic memory/search without hardwiring any vendor API.

Design principles
-----------------
- No network dependency by default.
- Small, boring interfaces.
- Plugin-friendly: a project can provide a better embedding model or vector index
  via entry points.

This module ships a tiny reference implementation that is:
- deterministic
- dependency-free
- good enough for small datasets

For serious workloads, install a plugin (e.g. sentence-transformers + faiss) and
register it via entrypoints.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import json
import math
import sqlite3
import threading
import hashlib


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------


class EmbeddingModel:
    """Embed text to a fixed-size vector (list[float])."""

    name: str = "embedding"

    def embed(self, text: str) -> List[float]:
        raise NotImplementedError


@dataclass
class HashEmbeddingModel(EmbeddingModel):
    """A deterministic local embedding (hashed bag-of-bytes).

    This is not 'semantic' in the modern sense, but it's stable, cheap,
    and dependency-free — good for plumbing, tests, and MVP.
    """

    dim: int = 256
    name: str = "hash"

    def embed(self, text: str) -> List[float]:
        b = (text or "").encode("utf-8", errors="ignore")
        vec = [0.0] * self.dim
        # chunk hashing
        for i in range(0, len(b), 32):
            h = hashlib.blake2b(b[i : i + 32], digest_size=16).digest()
            for j, byte in enumerate(h):
                vec[(j + i) % self.dim] += float(byte)
        # L2 normalize
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]


# ---------------------------------------------------------------------------
# Vector store
# ---------------------------------------------------------------------------


class VectorStore:
    """Store and search vectors by scope."""

    name: str = "vector"

    def add(self, scope: str, *, text: str, vector: Sequence[float], meta: Optional[Dict[str, Any]] = None) -> str:
        raise NotImplementedError

    def search(self, scope: str, *, vector: Sequence[float], k: int = 5) -> List[Dict[str, Any]]:
        raise NotImplementedError


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    num = 0.0
    da = 0.0
    db = 0.0
    for x, y in zip(a, b):
        num += float(x) * float(y)
        da += float(x) * float(x)
        db += float(y) * float(y)
    if da <= 0.0 or db <= 0.0:
        return 0.0
    return num / math.sqrt(da * db)


class SQLiteVectorStore(VectorStore):
    """Tiny sqlite vector store.

    Stores vectors as JSON arrays. Search is Python-side, so it is not meant
    for huge datasets — but it is very reliable for MVP and community plugins.
    """

    name = "sqlite"

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._lock = threading.Lock()
        self._conn.row_factory = sqlite3.Row
        self._migrate()

    def _migrate(self):
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS vectors(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scope TEXT NOT NULL,
                    text TEXT,
                    vec_json TEXT NOT NULL,
                    meta_json TEXT
                )
                """
            )
            cur.execute("CREATE INDEX IF NOT EXISTS idx_vectors_scope ON vectors(scope)")
            self._conn.commit()

    def add(self, scope: str, *, text: str, vector: Sequence[float], meta: Optional[Dict[str, Any]] = None) -> str:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                "INSERT INTO vectors(scope, text, vec_json, meta_json) VALUES (?,?,?,?)",
                (scope, text, json.dumps(list(vector)), json.dumps(meta) if meta is not None else None),
            )
            self._conn.commit()
            return str(cur.lastrowid)

    def search(self, scope: str, *, vector: Sequence[float], k: int = 5) -> List[Dict[str, Any]]:
        with self._lock:
            cur = self._conn.cursor()
            rows = cur.execute("SELECT * FROM vectors WHERE scope=?", (scope,)).fetchall()
        scored: List[Tuple[float, sqlite3.Row]] = []
        for r in rows:
            try:
                v = json.loads(r["vec_json"]) if r["vec_json"] else []
                if not isinstance(v, list):
                    continue
                score = _cosine(vector, v)
                scored.append((score, r))
            except Exception:
                continue
        scored.sort(key=lambda t: t[0], reverse=True)
        out: List[Dict[str, Any]] = []
        for score, r in scored[: int(k)]:
            out.append(
                {
                    "id": str(r["id"]),
                    "scope": r["scope"],
                    "text": r["text"],
                    "score": float(score),
                    "meta": json.loads(r["meta_json"]) if r["meta_json"] else None,
                }
            )
        return out


# ---------------------------------------------------------------------------
# Plugin loading helpers
# ---------------------------------------------------------------------------


def load_embedding_entrypoints(group: str = "blockbus.embeddings") -> Dict[str, EmbeddingModel]:
    """Load embedding models from entry points (best-effort)."""
    models: Dict[str, EmbeddingModel] = {}
    try:
        import importlib.metadata as md

        eps = md.entry_points()
        candidates = eps.select(group=group) if hasattr(eps, "select") else eps.get(group, [])
        for ep in candidates:
            try:
                obj = ep.load()
                inst = obj() if callable(obj) else obj
                if isinstance(inst, EmbeddingModel):
                    models[getattr(inst, "name", ep.name)] = inst
            except Exception:
                continue
    except Exception:
        pass
    return models


def load_vectorstore_entrypoints(group: str = "blockbus.vectorstores") -> Dict[str, Any]:
    stores: Dict[str, Any] = {}
    try:
        import importlib.metadata as md

        eps = md.entry_points()
        candidates = eps.select(group=group) if hasattr(eps, "select") else eps.get(group, [])
        for ep in candidates:
            try:
                obj = ep.load()
                stores[ep.name] = obj
            except Exception:
                continue
    except Exception:
        pass
    return stores
