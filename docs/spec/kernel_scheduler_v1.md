# Kernel scheduler v1

BlockBus deliberately keeps the kernel small and generic.
It only knows how to:
- execute nodes
- evaluate `when` (timing)
- evaluate `gate` (contract/policy)
- schedule the next node(s)

This document standardizes the **scheduling strategy**.

## 1) edge_strategy

`RuntimeKernel(edge_strategy=...)` controls how outgoing edges are scheduled.

Supported values:

- `"first"` (default):
  - Evaluate outgoing edges in order
  - Take the **first** edge where `when` and `gate` both pass
  - Schedule only that destination

- `"all"`:
  - Evaluate outgoing edges in order
  - For every edge where `when` and `gate` both pass, schedule its destination
  - Scheduling uses an internal FIFO queue (deterministic order)

Notes:
- In `all` mode, **state is shared** across branches.
  This keeps the kernel simple and makes it easy to integrate into other projects.
  If you need per-branch state isolation, that is a higher-level feature (future).

## 2) Events

For each evaluated edge:
- on pass: `kernel.edge.fired` (and optionally the legacy alias `kernel.edge.fire`)
- on fail: `kernel.edge.blocked`

In `all` mode, multiple `kernel.edge.fired` events may appear after one node.

## 3) CLI / UI

CLI supports:
- `blockbus run --edge-strategy all ...`
- `blockbus graph run --edge-strategy all ...`

UI run (dev bridge) may pass `edge_strategy` in the JSON payload.


## Legacy edge events

The canonical edge event is `kernel.edge.fired`.

For backward compatibility, the kernel can optionally emit `kernel.edge.fire` (legacy alias).
This is controlled by the kernel option `emit_legacy_edge_fire` (default: false).

UIs and parsers should accept both, and may deduplicate legacy aliases if both are present.
