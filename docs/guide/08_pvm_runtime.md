# PVM-lite runtime (advanced)

BlockBus has **two complementary layers**:

1) **Circuit DSL + Python Stack** (high-level, user-friendly)
   - `blockbus` CLI
   - `blockbus.circuit` (YAML “wiring” with multi-input/multi-output, fan-out, fan-in, conditionals, loops)
   - `blockbus.blocks` / `blockbus.stack` (simple Python building blocks)

2) **PVM-lite runtime** (trace-first, verifiable, extensible)
   - Typed **Message M** with epistemic status and privacy scope
   - **OBS / EVID / ACT / DECISION / METRIC**
   - Explicit **verify → commit → execute → render**
   - Designed for long-lived projects: strong traceability and migration-friendly memory backends

This guide is for layer (2). You can mix both layers: e.g. use Circuit DSL for orchestration,
and inside a node call the PVM runtime for strict “claim discipline”.

---

## Quick start

```python
from blockbus.runtime.runner import Runner
from blockbus.runtime.compiler_llm import LLMJsonCompiler
from blockbus.adapters.openai_adapter import OpenAIAdapter
from blockbus.runtime.memory import SQLiteBackend

runner = Runner()

# Durable memory (shared with high-level API)
runner.memory = SQLiteBackend.open("data/blockbus.sqlite")

# Tools
def search(args: dict) -> dict:
    q = args.get("q", "")
    return {"results": [f"fake result for {q}"]}

runner.tools.register("search", search)

# LLM compiler that proposes ACTs (JSON)
runner.compiler = LLMJsonCompiler(
    llm=OpenAIAdapter(),
    model="gpt-4.1-mini",  # choose your model
)

out = runner.run_text("Cherche des infos sur X puis résume.")
print(out.text)
```

---

## Mental model

### Message M

The runtime’s “atom” is `blockbus.message.Message`. It wraps:

- identifiers (`id`, `trace_id`, `scene_id`)
- routing (`sender`, `recipient`)
- epistemic status (`fact|hypothesis|plan|value|fiction`, confidence)
- privacy scope (`private|family|project|public`)
- payload (free text or structured payload via `schema`)

### ACT

An `ACT` is a *typed cognitive act*:

- `op` (operator name)
- `pre` / `post` conditions (strings, verified by deterministic checks)
- `effects` (e.g. `call:search`, `write:memory.private`, `emit:user.answer`)
- `proof` links to `EVID` (evidence objects)

### Verify → Commit

LLMs do not “do” things in PVM-lite. They **propose** ACTs; deterministic verifiers check:
- “facts require evidence”
- “tool calls require permission”
- “writes to shared memory require consent”

Only then can an ACT be committed into the trace.

---

## Where to extend

- Add new **verifiers**: `blockbus.runtime.verifiers`
- Add new **operators** (effects interpretation): `blockbus.runtime.executor`
- Add **connectors** (message morphisms): `blockbus.connectors`
- Add new structured payload schemas: `blockbus.schemas.core`

---

## Memory backends

High-level memory lives in `blockbus.memory` (SQLite + migrations).
PVM-lite uses a tiny `write/search` protocol in `blockbus.runtime.memory`.

Use `SQLiteBackend.open(path)` to reuse the durable SQLite storage.

---

## When to choose PVM-lite vs Circuit DSL

Use **Circuit DSL** when you want:
- fast wiring, multi-IO, fan-out/fan-in, conditional routing
- user-friendly workflows
- “graph-as-config”

Use **PVM-lite** when you need:
- strict trace and epistemic discipline
- permission/consent gates as invariants
- long-term auditability of “what happened and why”
