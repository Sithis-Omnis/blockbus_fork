# Ingress gates v1 (fan-in coordination)

BlockBus v21-B2 introduces a minimal **fan-in** building block that stays faithful to the project philosophy:

- **Messages are still Message M** (wire format), traced and preserved.
- **Contracts are still gates**.
- **Transforms are still ops**.
- The kernel remains simple: the scheduler can enqueue multiple destinations (fan-out), while fan-in is expressed as a **gate-driven rendezvous**.

This spec defines the first ingress gate:

- `ingress.join` — collect messages into slots until a required set is present.

## `ingress.join`

### Intent

Attach `ingress.join` to edges that target the same merge node. Each edge stores the current message into a per-run ingress buffer under a named **slot**. The edge is **blocked** until all required slots are present; the last arriving edge unblocks and schedules the merge node.

### Gate shape

```json
{
  "type": "ingress.join",
  "group": "merge1",
  "slot": "a",
  "require": ["a", "b"],
  "input": "out"
}
```

### Parameters

- `group` (string, optional): ingress group key. Default is the destination node id (`edge_info.dst_node`).
- `slot` (string, optional): slot name for this edge. Default is the source node id (`edge_info.src_node`).
- `require` (list[string], optional): list of slot names required before allowing the edge. If empty/missing, the gate always allows.
- `input` / `inputs` (optional): message selector(s) from the current MessageBundle. Same semantics as `message/schema` gates:
  - `"last"` (default)
  - `"out"`, `"out.result"`, … (bundle channel names)
  - `"port:<name>"`

### State

`ingress.join` writes into the run state under `state._bb.ingress`:

- `state._bb.ingress[group].slots[slot] = <MessageWire>`
- `state._bb.ingress[group].require = [...]` (if provided)
- `state._bb.ingress[group].ready = true|false`

### Events

When an `event_sink` is present, `ingress.join` emits lightweight events:

- `kernel.ingress.slot` — emitted each time a slot is recorded, includes `group`, `slot`, `ready`, and the currently available slots.

## Merge op

`ingress.join` is typically paired with the built-in op `ingress.merge_text`, which reads `state._bb.ingress[group].slots`, extracts a best-effort text view from each Message M, merges them, and emits `data.text/v1`.

