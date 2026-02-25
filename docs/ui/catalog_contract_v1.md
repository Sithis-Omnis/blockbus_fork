# UI Catalog Contract v1

This document defines the **non-normative** JSON object exported by:

- `blockbus catalog export`

The goal is to give a graphical editor (no-code UI) everything it needs to:
- build a block palette (ops)
- generate parameter forms (OpSpec JSON Schema)
- show ports/contracts (OpPort)
- optionally decorate blocks (UI metadata)
- know which structured schemas exist (for message editors / repair UI)

This catalog is **best-effort**:
- missing OpSpec or missing UI metadata does not prevent export
- UI metadata failures are captured as `ui_provider_errors`
- the runtime does **not** depend on this file

## Command

```bash
blockbus catalog export --project . --out ui_catalog.json
```

## JSON shape

```json
{
  "catalog_version": 1,
  "generated_at": "2026-02-22T12:00:00+00:00",
  "project": {"root": "/abs/path/to/project"},
  "ops": [
    {
      "name": "memory.search",
      "origin": "builtin",
      "module": "blockbus.circuit.runtime_execute",
      "doc": "Search memory backend and write `memory.context`.",
      "spec": { "... OpSpec JSON ..." },
      "ui": { "... optional BlockUIMeta ..." }
    }
  ],
  "schemas": ["llm.output/v1", "tool.call/v1", "..."],
  "ui_provider_errors": [
    {"provider": "mypkg.ui:register", "error": "..." }
  ]
}
```

### Fields

- `ops[*].origin`:
  - `builtin` = shipped with BlockBus
  - `plugin` = loaded from entrypoints or imported modules
  - `local` = typically generated stubs (doctor/craft-local)

