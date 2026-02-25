# Agents and Teams in BlockBus (conceptual)

Many people hear “metalangage for LLMs” and expect **agents** and **teams** out of the box.

BlockBus does support that — but as **composable circuits** rather than a large opinionated framework.

---

## Mental model

### Circuit
A circuit is a sequence/graph of steps (nodes) with:

- a shared **run state** (`state`) carrying `input`, `vars`, `memory`, `llm`, `output` *(legacy alias: `env`)*
- **multi-input / multi-output** wiring (`in:` / `out:`)
- **control-flow** (lowered to kernel nodes): `flow.if`, `flow.until`, `flow.foreach`, `flow.parallel`
- an execution **trace** (every run produces structured trace entries)

### Agent (pattern)
An “agent” is typically just a circuit with:

1. `input.normalize`
2. `memory.search` (retrieve relevant context)
3. prompt/messages assembly (`prompt.compose` / `prompt.load` / templates)
4. `llm.chat` or `llm.prompt`
5. optional `tools.call`
6. `memory.add`
7. `output.text`

The “reflexive” part is just **one more sub-loop**:
- ask the LLM to output a plan + self-critique (often JSON)
- optionally call a tool
- then ask the LLM to produce the final answer

See: `examples/projects/agent_reflexive/`.

### Team (pattern)
A “team” is a higher-level circuit that runs multiple “agent roles” in a loop, e.g.:

- writer produces a draft
- reviewer critiques the draft (approve / feedback)
- writer revises
- stop when approved or when a max-iteration policy triggers

See: `examples/projects/dev_team/`.

---

## Why we avoid a big Agent/Team framework (for now)

BlockBus’ priorities:

1. **Compatibility**: can embed into other projects (LangChain, custom apps) and host any LLM/tool/human node.
2. **Totality**: can represent *any* pipeline via user-defined nodes + control-flow.
3. **Meta-modularity**: “base” stays small; optional extras come via plugins (`blockbus[openai]`, domain packs, etc.)
4. **No-code friendliness**: YAML circuits should stay understandable without deep Python.

A rigid Agent/Team class hierarchy too early would freeze the wrong abstractions.
We’ll add higher-level wrappers only once the kernel+IR contracts are stable.

---

## Practical recipe (what to tell a newcomer)

1) Start with Regime 1:
- `blockbus init myproj`
- edit `circuits/*.yaml`
- run with `blockbus run`

2) When you outgrow YAML:
- move parts into Python operators (`@op(...)`) and tools
- keep orchestration in YAML

3) When you want full Python control:
- build/execute IR graphs directly (Regime 2)

