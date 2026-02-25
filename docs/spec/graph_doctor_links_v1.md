# Graph Doctor: link suggestions v1

This note documents the *minimal* “link doctor” behavior added to `blockbus graph doctor`.

Goals:
- Help headless workflows (CI / no UI) by listing compatible links between existing nodes.
- Keep the runtime philosophy: **contracts are gates**, **Message M is the unifier**, UI is optional.
- Keep edits safe: link autofix only inserts edges/transducers; it does **not** change node params.

## CLI flags

### Suggest compatible links

```bash
blockbus graph doctor --graph graph.json --suggest-links
```

Options:
- `--suggest-links-max-chain 0|1|2` (default: 2)
- `--suggest-links-limit N` (default: 120)

Output:
- Adds `link_suggestions: [...]` to the JSON report.

Each suggestion contains:
- `src`, `dst`
- `src_port`, `dst_port`
- `overlap` (direct schema overlaps, best-effort)
- optional `chain` (transducer ops to insert, depth ≤ 2)

### Apply top suggestions (safe autofix)

```bash
blockbus graph doctor --graph graph.json --autofix-links --autofix-add-gates
```

Options:
- `--autofix-links-max N` (default: 5)
- `--autofix-links-out <path>` (default: `graph.links_autofixed.json`)

Behavior:
- Inserts **direct edges** for direct suggestions.
- Inserts **transducer nodes + edges** for chain suggestions.
- Optionally adds a `port_contract` gate (recommended: `--autofix-add-gates`).
- **Does not** modify node params (no auto-wire).

## Notes

- Compatibility uses OpSpec `in_ports/out_ports` schema overlaps.
- `tools.call` outputs are enriched from ToolSpec `outputs` when the tool can be resolved from node params.
- Transducer chains are discovered via ops whose name starts with `transduce.`.
