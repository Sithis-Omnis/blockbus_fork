# Views & Extraction (v28-D2)

BlockBus circuits are built around **Message M** (structured, typed payloads).

In practice, humans (and UIs) often want *simple projections* of those messages:

- a **text view** for display, copy/paste, and prompt composition
- a **JSON view** for inspection, chaining, and “structured outputs”

v28-D2 makes those views first-class and adds one high-leverage transducer:
`transduce.extract`.

---

## View schemas

### `data.text/v1`

Minimal stable schema:

```json
{ "schema": "data.text/v1", "text": "..." }
```

Used by:
- `input.user_text`
- `transduce.to_text`
- `transduce.extract (as=data.text/v1)`
- `ingress.merge_text`
- `output.text` (sink, pass-through)

### `data.json/v1`

Minimal stable schema:

```json
{ "schema": "data.json/v1", "value": {"any": "json"} }
```

Optional fields:
- `ok` (bool): best-effort success flag (e.g. parse ok / path found)
- `error` (string): best-effort diagnostic when `ok=false`

Used by:
- `transduce.parse_json`
- `transduce.extract (as=data.json/v1)`
- `output.json` (sink, pass-through)

---

## `transduce.extract`

**Goal:** project *any* structured message into a stable view (text or JSON) by extracting a field.

### Params

- `path` (string): dotted path with optional list indexing.
  - example: `payload.structured.result.items[0].title`
  - empty/missing path means “use the root object” (stable message dict)
- `as`: `data.text/v1` (default) or `data.json/v1`
- `input`: optional MessageBundle selector
  - `primary` / `last` (default)
  - `out` / `out.result` / `out.<name>`
  - `port:<name>` (alias for bundle channel)
- `default`: optional fallback value if extraction fails
- `set_primary` (bool, default true): whether the produced view becomes the primary message
- `emit_event` (bool, default true): emits a `transduce.extract` event for UI inspection

### Example (Regime 2 / Python)

```python
from blockbus.project import Project
from blockbus.ir.graph import CognitiveGraph, IRNode, IREdge

p = Project.load('.')
g = CognitiveGraph()
g.add_node(IRNode('n0', op='tools.call', params={'name': 'demo.json_string', 'args': {'prompt': 'hi'}}))
g.add_node(IRNode('n1', op='transduce.extract', params={'path': 'payload.structured.result.answer', 'as': 'data.text/v1'}))
g.add_node(IRNode('n2', op='output.text', params={'select': 'primary'}))
g.add_edge(IREdge('n0','n1'))
g.add_edge(IREdge('n1','n2'))
g.entry = 'n0'
```

### Example (Regime 1 / YAML-like)

```yaml
- tools.call:
    name: demo.json_string
    args: { prompt: "hi" }
- transduce.extract:
    path: payload.structured.result.answer
    as: data.text/v1
- output.text: {}
```

---

## `output.json`

`output.json` is a **sink** like `output.text`:

- it writes `env.output.json`
- it is **pass-through** (does not change the primary message)
- it emits an `output.json` event (viewer-friendly)

### Params

- `select`: `primary` | `port:<name>` | `schema:<uri>` | `env:<dotted.path>` (default `primary`)
- `overwrite` (bool, default false): keep an existing `output.json` unless explicitly overwritten
- `default`: fallback value when nothing can be extracted (default null)

### Notes

- If the selected message is `data.json/v1`, we store its `value`.
- If the selected message is other structured schemas, we store a best-effort JSON representation.
- If a selected text looks like JSON, we parse it best-effort (size capped).

---

## Normal vs Expert UI

In **Normal mode**, you can typically chain:

`tools.call → transduce.extract → output.json` (or `output.text`)

without adding gates manually. Gates remain available (and fail-closed by default), but views are designed to reduce “glue” steps.
