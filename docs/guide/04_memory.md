# Memory

Default backend: **SQLite** with migration support.

Scopes are strings like:
- `private:chat`
- `private:facts`
- `family:shared` (if you later add consent rules)

Operations:
- `memory.add(scope, text/json)`
- `memory.search(scope, query, k)`

Search uses FTS5 when available, otherwise a LIKE fallback.

## Optional: semantic memory (local-first)

BlockBus can optionally enable a **local** vector store and embedder.
This is designed to work **without any external API**.

Config (`blockbus.toml`):

```toml
[vector]
enabled = true
backend = "sqlite"         # sqlite | <plugin name>
db_path = "blockbus_vectors.db"
embedder = "hash"          # hash | <plugin name>
dim = 256
```

Built-in ops (only available when enabled):
- `memory.embed_add`
- `memory.embed_search`
- `memory.hybrid_search`  (FTS + vector)

For serious embeddings (sentence-transformers, faiss), use a plugin and register
via entry points (`blockbus.embeddings`, `blockbus.vectorstores`).
