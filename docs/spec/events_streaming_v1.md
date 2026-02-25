# Events & streaming hooks v1

BlockBus events are **plain dicts**.

Why: they are easy to stream (SSE/WebSocket), store, and project into a graph UI.
No heavy event classes.

## 1) How to receive events

### Kernel-level

The `RuntimeKernel` emits events if an `event_sink` callable is provided.

```python
from blockbus.core.kernel import RuntimeKernel

kernel = RuntimeKernel(event_sink=lambda ev: print(ev))
kernel.run(graph, state=env, ctx=project, execute_node=execute)
```

### Regime 2 helper

`blockbus.runtime.run.run_graph()` exposes `event_sink=`:

```python
from blockbus.runtime.run import run_graph

final_env = run_graph(project, graph, input_text="hello", event_sink=print)
```

## 2) Canonical event fields

Every event should be a JSON-serializable dict.

Recommended fields:
- `type` (str) — event name
- `ts` (str) — UTC ISO timestamp
- `run_id` (str, optional) — if your host app assigns one
- `step` (int, optional) — kernel step counter

Kernel automatically adds `step` (and `run_id` if `ctx` is a `RunContext`).

## 3) Canonical kernel event types

Emitted by the kernel:
- `kernel.node.start` `{node_id, op}`
- `kernel.node.end` `{node_id, op}`
- `kernel.edge.fired` `{src, dst, when, gate, gate_result, src_port, dst_port}`
- `kernel.edge.fire` `{src, dst, ...}` (legacy alias; may be emitted for backward compatibility)
- `kernel.edge.blocked` `{src, dst, blocked_by, gate_result, src_port, dst_port}`

Emitted by built-in ops (via `runtime_execute._trace_message`) when an event sink is present:
- `kernel.message` `{node_id, message}`

Where `message` is a **wire envelope**: `{core, ext?}` (see Message M spec).

## 4) Suggested streaming-friendly event types (conventions)

BlockBus does not *require* these, but they are useful when you integrate a streaming LLM/tool provider.

- `llm.stream.delta` `{node_id, text_delta, is_final?}`
- `tool.stream.partial` `{node_id, tool_name, partial}`
- `kernel.stream.progress` `{node_id, pct}`

A host app can emit these from adapters (e.g. OpenAI streaming) without changing the kernel.


## Legacy edge events

The canonical edge event is `kernel.edge.fired`.

For backward compatibility, the kernel can optionally emit `kernel.edge.fire` (legacy alias).
This is controlled by the kernel option `emit_legacy_edge_fire` (default: false).

UIs and parsers should accept both, and may deduplicate legacy aliases if both are present.
