# BlockBus — Assistant Prompt (repo map + intent)

This document is for *contributors/assistants* working on BlockBus. It provides an instant mental model of the **physical architecture**, the **functional architecture**, the **design invariants**, the **current state**, and the **next milestones**.

## 0) One‑line purpose

**BlockBus is a small, composable orchestration grammar (Message M + IR + gates) for LLM-centric workflows and general pipelines, expressible as a graph, with explicit `when` (condition) and `gate` (contract) on every edge. The kernel is a reference executor — present but not mandatory.**

### Anti relecture complète (mandatory)
Before any significant work:
1) read `./PROJECT_MEMORY.md` (source of truth, short)
2) then read `./ITERATION_LOG.md` (chronological changes)

## 1) Non‑negotiable invariants

1. **Composable / “overlay”**: BlockBus must graft onto existing codebases (Regime 2 / code‑first), not replace them.
2. **Graph‑projectable**: every run must be representable as a graph (nodes/edges), and the source definition must be graph‑representable.
3. **Strict surface, flexible interior**: core IR/kernel must stay small and stable; richer “cognitive semantics” is an optional extension.
4. **Fail‑closed gates**: if a gate/when can’t be evaluated, it should block (unless user config says otherwise).
5. **Multi‑modality**: messages/payloads are not only text; attachments and structured outputs are first‑class.
6. **Multiple ports**: nodes can have multiple in/out ports; edges may specify port routing.

## 2) Key concepts (functional)

- **Message M** (`blockbus.message.Message`): stable envelope used as the lingua franca.
- **IR graph** (`blockbus.ir.graph`): `IRNode(op, params)` + `IREdge(when, gate, ports)` + `CognitiveGraph`.
- **Kernel** (`blockbus.core.kernel.RuntimeKernel`): reference executor that executes the IR by:
  1) calling a node executor,
  2) evaluating edge `when` then edge `gate`,
  3) emitting trace events.
- **RunState** (`blockbus.core.state.RunState`): mutable mapping during a run.
  - preferred name: `state` (legacy alias: `env`).
- **Ports**: metadata on edges (`src_port`, `dst_port`) used for trace/graph projection (no heavy semantics in kernel).
  - Optional validation via Gates v1 (see `src/blockbus/gates.py`).

- **ToolHub + ToolSpec**: tools are external but describable via `tool.spec/v1` (Message M structured).
  - `tools.call` is the *single* builtin op that invokes tools.
  - Project-level **ToolProfiles** provide stable names and defaults.

`when = condition/quand` and `gate = contract/contrat`.

## 3) Physical architecture (repo layout)

```
blockbus_pr/
  src/blockbus/
    message.py                 # Message M: envelope + small extensions (privacy/epi/modulation/trace)
    gates.py                   # Gates v1: fail-closed contracts on edges
    ports.py                   # PortSpec minimal (kind/schema)
    schemas/core.py            # Structured payload schemas (URIs)

    tools.py                   # ToolHub + providers
    toolspec.py                # ToolSpec decorators + registry (tool.spec/v1 payload)

    core/
      kernel.py                # RuntimeKernel: scheduling + when/gate checks + events
      state.py                 # RunState / RunContext (preferred naming; env compatibility)

    ir/
      graph.py                 # IRNode/IREdge/CognitiveGraph (op/when/ports + legacy aliases)

    dsl/
      builder.py               # Builder() for Regime 2 graph construction

    runtime/
      run.py                   # higher-level runtime utilities (optional)

    circuit/
      schema.py                # YAML circuit schema
      compile.py               # YAML -> CognitiveGraph
      runner.py                # run_circuit(): loads YAML, compiles, runs
      runtime_execute.py       # IR node execution via opspec step executor

    ui/
      builtin.py               # Optional UI hints for built-in ops

    ops/
      spec.py                  # Operator spec (params schema + optional ports)
      registry.py              # Operator registry (plugins)

    adapters/
      openai_adapter.py        # Provider adapters (optional extras)

    cli.py                     # Typer CLI (init, run, chat, secrets, ops)

  docs/
    kernel_ir_spec.md          # Kernel-level IR spec (op/when/gate/ports)
    assistant_prompt.md        # (this file)
    spec/                       # normative-ish specs (manual, not auto-generated)
```

## 4) How it runs end‑to‑end

### A) YAML (Regime 1)

1. A YAML circuit is parsed (`circuit/schema.py`).
2. It is compiled into a `CognitiveGraph` (`circuit/compile.py`).
3. `RuntimeKernel.run()` executes it (`circuit/runner.py`).
4. Node execution calls `ops.spec.exec_step()` through `circuit/runtime_execute.py`.

### B) Python (Regime 2 / code‑first)

1. Developer builds a graph with `Builder()` (`dsl/builder.py`).
2. They run it with `runtime.run_graph()` or by calling `RuntimeKernel` directly.
3. They can also “wrap” existing calls and progressively adopt BlockBus.

## 5) What is “stable core” vs “optional cognitive semantics”

### Stable core (must stay small)

- Message envelope (`Message` minimal invariants)
- IR (`op`, `when`, `gate`, `ports`)
- Kernel scheduling + trace events
- DSL builder + YAML compile/run

### Optional extension (installable/enableable)

- rich semantic fields (speech acts, epistemic packs, modulation bus, ToM registers, critics)
- domain‑specific validators
- higher level agent patterns

The extension must not infect the kernel with large schemas; it should plug via:
- operator plugins
- gate registries
- message extensions

## 6) Current state (as of this repo)

- `state` naming introduced via `RunState` (legacy `env` preserved).
- IR now uses `op` and `when` with legacy aliases (`opcode`, `condition`).
- Ports are supported on edges (UI handles -> src_port/dst_port).
- MessageBundle best-effort exists in `state["_bb"]` (last_message + last_by_port).
- `tools.call` publishes `out.result` (tool.result/v1) and typed outputs `out/out.<name>` when ToolSpec provides them.
- UI includes: dynamic ports, auto `port_contract`, ToolProfiles editor.

Next milestone:
- v21-A: UI auto-wire + transducer suggestion/insertion (no kernel change)
- v21-B: kernel fan-out scheduling (edge_strategy=all + queue)

## 7) Known gaps / problems

1. **Gate registry spec** is minimal (currently: optional callable in `state['_bb']['gates']`). Needs a documented interface.
2. **Ports are metadata only**: no validation that nodes declare ports. (Intended, but must be documented.)
3. **Streaming** is not standardized in core (some providers can stream; core needs a consistent trace/event shape).
4. **Memory**: core schema `memory.op/v1` exists, but built-in runtime ops must stay consistent with it.
5. **CLI init** exists but “upgrade/migrate” workflows (backup, overwrite policy) still need strong UX.

## 8) Next milestones (recommended order)

1. **Stabilize Message M**:
   - define strict “core layer” vs optional “extensions” (see `Message.core_dict()` / `ext_dict()`).
   - publish `docs/message_m_spec.md`.
2. **Port contracts**:
   - define how ops declare ports (opspec metadata) and how graphs can be validated (optional strict mode).
3. **Gate system v1**:
   - add a small schema for common gates (`require_paths`, `deny_paths`, `expr`, `policy_ref`).
   - add CLI tooling to list/validate gates in a project.
4. **Streaming v1**:
   - unify streaming events (`kernel.stream.delta`, `llm.stream.delta`, etc.) without tying to any provider.
5. **Cognitive semantics extension**:
   - put cognition/epistemic/modulation schemas behind an optional extra and docs.

## 9) Design guardrails

- Avoid a “giant schema” in core. Prefer small primitives + plugins.
- Prefer *strict by default* for anything that can change system behavior.
- Prefer compatibility helpers (aliases) over sudden breaking changes.

