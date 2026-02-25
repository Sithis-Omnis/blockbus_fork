# UI metadata v1 (optional)

BlockBus supports *optional* UI hints for blocks/operators.

This layer is **non-normative**:
- The kernel/runtime does **not** require it.
- Missing or broken UI plugins must **never** break execution.

## Why not store UI hints in OpSpec?

`OpSpec` describes runtime contracts (ports, input/output types). UI hints (icon,
palette category, human labels) evolve faster and may differ across UIs.

So UI hints live in a separate registry: `blockbus.ui`.

## Data model

The UI entry model is `BlockUIMeta`:

- `op` (required): operator name
- `label`, `category`, `icon`, `description`: presentation fields
- `tags`, `color`: optional UI hints
- `input_labels`, `output_labels`: optional port labels for display
- `examples`: optional tooltip snippets

## Loading providers

Providers are discovered via Python entrypoints:

```toml
[project.entry-points."blockbus.ui"]
my_ui = "mypkg.ui:register"
```

Where `register(registry)` calls `registry.register(...)`.

Providers may also return a mapping/list, but `register(registry)` is preferred.

### Allowlist mode

If your project uses `[plugins].allow = [...]`, entrypoints are filtered in a
fail-closed way. In v24+ we accept allow tokens that match either:

- the entrypoint name (`ep.name`) **or**
- the distribution name (`ep.dist.name`)

Recommendation for pack authors: use a **consistent entrypoint name** across
groups (`blockbus.pack`, `blockbus.ui`, `blockbus.ops`, …) to avoid surprises.

## Exports

When running with `--export --include-ui`, BlockBus writes:

- `runs/<id>/graph.json` (normative, IR)
- `runs/<id>/events.ndjson` (normative, events)
- `runs/<id>/state.json` (normative, state)
- `runs/<id>/ui.json` (**optional**, UI metadata)

`ui.json` shape:

```json
{
  "version": 1,
  "items": {
    "llm.chat": {"op": "llm.chat", "label": "Chat", "category": "llm", "icon": "messages-square"}
  }
}
```
