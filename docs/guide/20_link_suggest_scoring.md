# Link suggestions scoring (v28‑D4)

BlockBus includes a conservative *link suggestion* helper used by:

- `blockbus graph doctor --suggest-links`
- `blockbus graph doctor --autofix-links`
- the UI (to propose wiring between nodes)

Its job is to propose **explicit** edges (or small transducer chains) based on **OpSpec port schemas**.
It is intentionally deterministic and local: it does **not** inspect runtime data.

## Normal vs Expert

- **Normal mode** (no gates): suggestions are applied without adding `port_contract` gates.
  - When a transducer chain is inserted and the source port is not `out`, BlockBus will **autowire** the first transducer parameter `input=<src_port>`.
  - This keeps the "no-gate" UX reliable.

- **Expert mode** (with gates): suggestions are applied with explicit `port_contract` gates.
  - Default is fail‑closed (`mode=block`).
  - `mode=warn` is explicit and emits events.

## Scoring priorities

The scoring is designed to favor *short*, *safe*, and *less lossy* conversions.

1) **Direct overlap wins**

If `src_port.schemas ∩ dst_port.schemas` is non‑empty, we suggest a direct edge.
This gets the highest score.

2) **Shorter transducer chains win**

When no direct overlap exists, BlockBus may suggest a transducer chain (depth ≤ 2).

- 1 hop is preferred over 2 hops.

3) **Lossless > lossy**

Some conversions destroy information (especially "stringify then parse").

Roughly:

- `transduce.extract(as=data.json/v1)` is preferred over JSON text parsing.
- `transduce.parse_json` is penalized.
- `transduce.to_text -> transduce.parse_json` is the most lossy chain and is penalized further.

4) **Views get a small bonus**

Producing `data.text/v1` or `data.json/v1` is UI‑friendly and aids composition, so view overlaps receive a small bonus.

## Explainability (reason)

Every suggestion carries a short, stable `reason` string.
It is designed for tooltips and CLI output.

Examples:

- `Direct overlap: data.json/v1`
- `No direct overlap. dst expects data.json/v1. Prefer transduce.extract(as=data.json/v1) over JSON text parsing (less lossy).`

## Example: tools.call → output.json

Often you want to expose tool output in the UI as JSON:

```yaml
- op: tools.call
  id: t0
  params:
    name: echo
    args: {x: 1}

- op: transduce.extract
  id: view
  params:
    as: data.json/v1
    path: ""   # root (whole message)

- op: output.json
  params:
    select: primary
    overwrite: true
```

`transduce.extract` is preferred because it projects structured results into a JSON view **without** a stringify+parse roundtrip.
