# Optional cognitive schemas (ToM) — `cog.*`

BlockBus core ships a **small set of canonical schemas** (see `schemas/core.py`).

For cognitive / theory-of-mind (ToM) patterns, you often want structured payloads that are:
- shareable across projects
- gateable (`gate: message/schema`)
- storable/traceable

But we do **not** want to hard-wire a single cognitive ontology into the core.

## 1) Design principle

- Core must remain permanently graftable.
- Unknown schemas must round-trip (supported via `StructuredUnknown`).
- If you *want* strict validation for cognitive payloads, register them explicitly.

## 2) Provided optional models

`src/blockbus/schemas/cog.py` contains **tiny reference models**:
- `cog.tom_profile/v1`
- `cog.reflexive_note/v1`

They are **not auto-registered** in the core registry.

## 3) Using them without registration

You can emit a Message with an unknown schema and still use it in gates:

```python
from blockbus.message import Message

m = Message.structured("cog.tom_profile/v1", {"target": "patient", "hypotheses": [{"h": "..."}]})
```

Because `schema` is carried in the payload, gates like `message/schema` work.

## 4) Registering for strict validation

```python
from blockbus.catalog import SchemaRegistry
from blockbus.schemas.cog import register_cog_schemas

reg = SchemaRegistry()
register_cog_schemas(reg)

validated = reg.validate({"schema": "cog.tom_profile/v1", "target": "patient", "hypotheses": []})
```

## 5) Naming guidance

- Prefer stable URIs: `cog.<noun>_<noun>/v1`
- Treat schema changes as breaking: bump `v2`.
- Keep cognitive payloads small. Put large artifacts in `assets` and reference them.
