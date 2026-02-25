# Gate IO v1 (Bundle-aware)

Gates are **contracts/policies** attached to edges (and, in the future, may also
exist at node ingress for fan-in).

Historically, a gate validated a single "last message". With MessageBundle,
gates can be modeled as:

> **Gate** : `Bundle_in → (allow|block, Bundle_out)`

This spec defines *selectors* and *results* while keeping v1 backward
compatibility.

## 1) Selectors

Gates MAY specify which message(s) they inspect.

### 1.1 `input`

Single selector string.

Supported forms:
- `"last"` (default): the primary message (`_bb.last_message`)
- `"port:<name>"`: message from `_bb.last_by_port[<name>]`
- `"<name>"`: treated as port name when `_bb.last_by_port` exists

Examples of `<name>`:
- `out` (primary output)
- `out.result` (stable wrapper from `tools.call`)
- `out.page` / `out.matches` (named outputs)

### 1.2 `inputs`

List of selectors. This allows N-ary checks and asymmetry.

Semantics depend on the gate type:
- For `message/schema`: **ANY** match passes by default (`mode="any"`).
- For `port_contract`: selectors define the candidate messages to test.

## 2) Primary selection

Some gates may transform or choose a "best" message. Gates MAY accept:

- `set_primary`:
  - `"matched"`: set the primary to the first matching message among inputs
  - `"port:<name>"`: set primary to that port if available
  - integer index (future)

When a gate sets primary, it updates `_bb.last_message` and, if present,
`_bb.primary_port`.

## 3) Output bundles

In v1 runtime, gates do not yet emit multiple new messages.

However, gates MAY:
- update the primary (selection)
- replace the primary via deterministic repair

Future extension: gates may return a full `MessageBundle` (N→M) and push
additional messages into trace/events.

## 4) Edge-aware configuration

Gates live on edges, so they can be parameterized by the wiring:
- `dst_port` / `src_port` are captured in edge metadata
- the UI should auto-fill `inputs` selectors based on ports (e.g. `out`,
  `out.result`)
