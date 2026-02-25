# 03 — Mémoire durable (SQLite + migrations)

Objectif : **projets longs** sans base de données spaghetti.

## Principes

- Schéma minimal (peu de tables)
- Items majoritairement *append-only* (on ajoute, on ne réécrit pas)
- Recherche texte via FTS5 si disponible
- Migrations versionnées (`schema_version`)

## Modèle de données (v1)

Table `memory_items` :

- `id` (uuid, pk)
- `scope` (ex: `private:chat`, `project:notes`)
- `kind` (`note`, `turn`, `fact`, ...)
- `text` (contenu principal)
- `json` (payload additionnel, extensible)
- `created_at`

Index FTS optionnel :
- `memory_fts(text, scope, item_id)`

## Bonnes pratiques

- Utiliser des *collections* explicites (`chat`, `facts`, `decisions`, `docs`, ...)
- Ne pas tout mettre dans un seul flux
- Prévoir un futur module de consolidation (sommeil) : résumé + déduplication

## API

```python
from blockbus.memory import SqliteMemory
from pathlib import Path

mem = SqliteMemory(Path("blockbus.db"))
mem.add("private:facts", "Le projet s’appelle Cogstack", {"source": "user"}, kind="fact")
hits = mem.search("private:facts", "Cogstack", top_k=3)
```

