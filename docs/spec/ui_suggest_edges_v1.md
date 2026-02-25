# UI Suggest Edges v1 (minimal)

## Goal
Provide a no‑code helper that proposes compatible connections (edges) between nodes using:

- `OpSpec.in_ports/out_ports`
- ToolSpec dynamic outputs for `tools.call` (`out.<name>`)
- Optional transducer insertion (1–2 hops)

This is **assistive** only: it does not change runtime semantics. The true run remains Python/CLI.

## Behavior

- A "Suggest edges" dialog lists candidate edges.
- Scope options:
  - From selected node
  - To selected node
  - All pairs

A suggestion can be:

- **Direct** (schema overlap) → add an edge + optional `port_contract` gate.
- **Via transducers** (<=2 hops) → insert transducer node(s) + connect chain.

### Filters and batch apply (v23-A.3)

The dialog also provides minimal filters:

- **Direct only**: show only direct schema overlaps.
- **Max chain**: 0/1/2 (limits transducer chain depth).
- **Category (dst)**: filter suggestions by destination node category.

You can also **select multiple suggestions** and apply them in one action.

### Explainability

Each suggestion shows a short “Reason”:

- Direct: lists the overlapping schemas (truncated).
- Via transducers: shows the chosen chain and a brief start/goal schema summary.

## Contracts

When a suggestion is applied, the UI (optionally) adds:

- `gate: {type:"port_contract", mode:"block", set_primary:"matched", input:<src_port?>}`

If `src_port` is not `out`, the gate uses `input=<src_port>` to validate the correct MessageBundle channel.

## Auto‑wire

When enabled (`ui_prefs.dev.autoWire=true`), the UI applies best‑effort parameter wiring for each created edge segment.

Key rules (non‑destructive):

- `llm.prompt.from_env = vars.<src>.<key>`
- `llm.chat.user_prompt = $vars.<src>.<key>`
- `prompt.compose.parts += {env: vars.<src>.<key>}`
- `prompt.save.from_env = vars.<src>.<key>`
- `memory.*_search.query = $vars.<src>.<key>`
- `transduce.*.input = <src_port>` (channel selection)

The UI never overwrites existing non-empty parameters.


## Modes (v23-A.5)

The dialog supports two UI modes:

- **Normal**: suggestions are applied **without configuring gates**. Edges are created with empty `gateText`.
  This keeps the workflow beginner-friendly; contracts can be added later if desired.
- **Expert**: the UI may add `port_contract` gates automatically (depending on `ui_prefs.dev.autoPortContract`).

## Dry-run preview and apply limit (v23-A.5)

- **Preview (dry-run)** shows a deterministic summary before applying:
  - number of suggestions that will be applied (after safety limit)
  - number of nodes/edges that will be inserted
  - number of gates (expert mode only)
- **Apply limit** caps how many suggestions are applied in one click.

All batch applies are atomic (one history entry), so **Undo/Redo** rolls back the whole operation.
