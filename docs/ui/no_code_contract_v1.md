# No-code UI contract (v1)

This document describes the *stable wire formats* a graphical UI can rely on.

BlockBus runtime does not depend on UI. The UI is a client.

## 1) Graph JSON (IR wire format)

Produced by:
- `blockbus run --export`  -> `runs/<id>/graph.json`
- `blockbus graph run --export` -> `runs/<id>/graph.json`

Shape:

```json
{
  "version": 1,
  "entry": "n0",
  "nodes": [
    {"id": "n0", "op": "input.normalize", "params": {}},
    {"id": "n1", "op": "llm.prompt", "params": {"template_file": "prompts/chat.prompt"}}
  ],
  "edges": [
    {"src": "n0", "dst": "n1", "when": null, "gate": {"type": "port_contract"}, "src_port": "out", "dst_port": "in"}
  ]
}
```

Notes:
- `gate` is preserved as-is (dict/str/null).
- `src_port` / `dst_port` are optional.
- UI layout (x/y) is intentionally NOT part of the IR wire format.
  Store it separately (recommended: UI-layer file), or embed it under `params._ui`.

## 2) Events stream (NDJSON)

Produced by:
- `--events out.ndjson`
- `--export` (writes `events.ndjson`)

Each line is a JSON object.

Core event types:
- `kernel.node.start` / `kernel.node.end`
- `kernel.edge.fire` / `kernel.edge.blocked`
- `kernel.message`  (emitted by built-in ops; includes message wire envelope)

Example `kernel.message`:

```json
{
  "type": "kernel.message",
  "ts": "2026-02-21T12:34:56.789Z",
  "node_id": "n2",
  "op": "tools.call",
  "message": {
    "core": {
      "meta": {...},
      "payload": {"kind": "structured", "structured": {"schema": "tool.result/v1", "tool_name": "x", "status": "ok", "result": {...}}},
      "epistemic": {...},
      "privacy": {...}
    },
    "ext": {"refs": {...}, "trace": {...}}
  }
}
```

## 3) State JSON

Produced by:
- `--state-out`
- `--export` -> `runs/<id>/state.json`

This is the final RunState mapping.

UI can read:
- `output.text`
- `trace` (wire envelopes)
- `_bb` (debug + last_message + last_edge)

## 4) Optional UI metadata (`ui.json`)

Produced by:
- `--include-ui` (only if UI plugins are installed)

Shape:

```json
{"version": 1, "items": {"llm.prompt": {"op": "llm.prompt", "label": "LLM Prompt", ...}}}
```

The runtime must not rely on this file.
