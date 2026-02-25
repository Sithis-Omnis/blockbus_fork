# MessageBundle v1

BlockBus transports information as **Message M** objects (core envelope + payload).
Historically, gates validated a single "last message". As the system grows toward
fan-out/fan-in execution and multi-output ops (e.g. `tools.call` producing both a
stable wrapper + a typed output), we standardize a small container.

## 1) Bundle

`MessageBundle` is an ordered collection of Message wires.

It supports:
- **N→M** transformations (gates may drop/add/split)
- **channels** (port-like names pointing to a message)
- a **primary** message (back-compat with the "last_message" model)

## 2) Runtime representation

Bundle is represented in runtime state under `env["_bb"]` as:

```json
{
  "last_message": {"core": {...}, "payload": {...}},
  "last_messages": [ {"core": {...}}, {"core": {...}} ],
  "last_by_port": {
    "out": {"core": {...}},
    "out.result": {"core": {...}}
  },
  "primary_port": "out"
}
```

Rules:
- `last_message` MUST reference the bundle's primary message.
- `last_messages` MAY be omitted (legacy). If present, it MUST contain at least
  the primary message.
- `last_by_port` MAY be omitted. If present, keys are *channel names*.
- `primary_port` MAY be omitted. If present, it indicates which channel maps to
  the primary.

## 3) Compatibility

Legacy gates and code paths read `last_message` only.

Bundle-aware logic SHOULD:
- prefer `last_by_port[port]` when a selector is provided
- otherwise use `last_message`

## 4) Multi-output ops

An op may publish multiple messages:

- one **stable wrapper** (e.g. `tool.result/v1`)
- one or more **typed outputs** (e.g. `web.page/v1`)

The op should publish all messages into the bundle and pick a primary.

Example (`tools.call`):
- channel `out.result` → `tool.result/v1` (always)
- channel `out` → typed output schema when possible, else wrapper
- channel `out.<name>` → additional named outputs when declared by ToolSpec
