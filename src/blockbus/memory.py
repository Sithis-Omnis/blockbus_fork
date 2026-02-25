from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
import json
import sqlite3
import threading
from pathlib import Path
from .utils import new_id, now_iso

class MemoryBackend:
    def add(self, scope: str, *, text: Optional[str]=None, data: Optional[Dict[str, Any]]=None, kind: str="note", meta: Optional[Dict[str, Any]]=None) -> str:
        raise NotImplementedError

    def search(self, scope: str, query: str, k: int = 5) -> List[Dict[str, Any]]:
        raise NotImplementedError


    def write(self, scope: str, item: Dict[str, Any]) -> str:
        """Compatibility helper for the PVM-lite runtime (write/search-top_k protocol)."""
        text = item.get("text") if isinstance(item, dict) else None
        data = item.get("data") if isinstance(item, dict) else None
        kind = item.get("kind", "note") if isinstance(item, dict) else "note"
        meta = item.get("meta") if isinstance(item, dict) else None
        # If text isn't provided, keep full dict as json payload.
        if data is None and isinstance(item, dict):
            data = item
        return self.add(scope, text=text, data=data, kind=kind, meta=meta)

    def search_top_k(self, scope: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Alias for :meth:`search` using 'top_k' naming."""
        return self.search(scope, query, k=top_k)

class SQLiteMemory(MemoryBackend):
    """SQLite memory with migrations and optional FTS5."""
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Allow safe use from multiple threads (e.g., flow.parallel mode=threads).
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._lock = threading.Lock()
        self._conn.row_factory = sqlite3.Row
        self.migrate()

    def migrate(self):
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            row = cur.execute("SELECT version FROM schema_version").fetchone()
            if row is None:
                cur.execute("INSERT INTO schema_version(version) VALUES (1)")
                self._conn.commit()
                self._migrate_to_v1()
            else:
                v = int(row["version"])
                if v < 1:
                    self._migrate_to_v1()
                    cur.execute("UPDATE schema_version SET version=1")
                    self._conn.commit()

    def _migrate_to_v1(self):
        cur = self._conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS memory_items(
            id TEXT PRIMARY KEY,
            ts TEXT NOT NULL,
            scope TEXT NOT NULL,
            kind TEXT NOT NULL,
            text TEXT,
            json TEXT,
            meta_json TEXT
        )""")
        # Try to create FTS5
        try:
            cur.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(id, scope, text, content='memory_items', content_rowid='rowid')""")
            # Triggers to sync
            cur.execute("""CREATE TRIGGER IF NOT EXISTS memory_ai AFTER INSERT ON memory_items BEGIN
                INSERT INTO memory_fts(rowid, id, scope, text) VALUES (new.rowid, new.id, new.scope, new.text);
            END;""")
            cur.execute("""CREATE TRIGGER IF NOT EXISTS memory_ad AFTER DELETE ON memory_items BEGIN
                INSERT INTO memory_fts(memory_fts, rowid, id, scope, text) VALUES('delete', old.rowid, old.id, old.scope, old.text);
            END;""")
            cur.execute("""CREATE TRIGGER IF NOT EXISTS memory_au AFTER UPDATE ON memory_items BEGIN
                INSERT INTO memory_fts(memory_fts, rowid, id, scope, text) VALUES('delete', old.rowid, old.id, old.scope, old.text);
                INSERT INTO memory_fts(rowid, id, scope, text) VALUES (new.rowid, new.id, new.scope, new.text);
            END;""")
        except Exception:
            # FTS not available: ignore
            pass
        self._conn.commit()

    def add(self, scope: str, *, text: Optional[str]=None, data: Optional[Dict[str, Any]]=None, kind: str="note", meta: Optional[Dict[str, Any]]=None) -> str:
        mid = new_id()
        with self._lock:
            cur = self._conn.cursor()
            cur.execute(
                "INSERT INTO memory_items(id, ts, scope, kind, text, json, meta_json) VALUES (?,?,?,?,?,?,?)",
                (mid, now_iso(), scope, kind, text, json.dumps(data) if data is not None else None, json.dumps(meta) if meta is not None else None),
            )
            self._conn.commit()
        return mid

    def search(self, scope: str, query: str, k: int = 5) -> List[Dict[str, Any]]:
        with self._lock:
            cur = self._conn.cursor()
            # FTS path
            has_fts = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='memory_fts'").fetchone() is not None
            rows = []
            if has_fts:
                try:
                    rows = cur.execute(
                        "SELECT m.* FROM memory_fts f JOIN memory_items m ON m.rowid = f.rowid WHERE m.scope=? AND memory_fts MATCH ? ORDER BY rank LIMIT ?",
                        (scope, query, k),
                    ).fetchall()
                except Exception:
                    rows = []
            if not rows:
                like = f"%{query}%"
                rows = cur.execute(
                    "SELECT * FROM memory_items WHERE scope=? AND text LIKE ? ORDER BY ts DESC LIMIT ?",
                    (scope, like, k),
                ).fetchall()
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "ts": r["ts"],
                "scope": r["scope"],
                "kind": r["kind"],
                "text": r["text"],
                "json": json.loads(r["json"]) if r["json"] else None,
                "meta": json.loads(r["meta_json"]) if r["meta_json"] else None,
            })
        return out
