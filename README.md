# BlockBus

BlockBus is a **code-first orchestration grammar** for Python systems (LLMs, tools, memory, humans-in-the-loop).
It gives you a common “circuit language” (nodes + gates + messages) to connect scripts that were never designed to work together.

BlockBus supports two usage modes:

- **Regime 1 (no‑code / low‑code):** write circuits in YAML and run them with the CLI.
- **Regime 2 (Python library):** *draw circuits in code* and execute them as a normal dependency.

> BlockBus is **not** (yet) an “agent builder UI”. Agents/teams are *patterns* you express as circuits.
> The stable core is the **IR graph + kernel + gates/contracts**.

---

## Install

BlockBus is currently installed **from source** (this repository).

**Python requirement:** 3.10+

### Cross-platform (recommended)

From the repo root:

```bash
python3 scripts/installer/install_blockbus.py
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\installer\install_blockbus.ps1
```

---

## Regime 2 (recommended for developers): draw a circuit in Python

### Agent-like pattern in one file (LLM + memory + tools)

BlockBus is not an “agent builder UI”, but **agent behaviors are just circuit patterns**.

```python
from blockbus import Project, Builder, E, run_graph

p = Project.init("./.tmp_blockbus", provider="ollama", model="llama3.1")

# Your tool: BlockBus does not own it.
p.tools.register("math.add", lambda a, b: a + b)

B = Builder(name="agent")
B.op("input.normalize")
B.op("memory.search", scope="private:chat", query="\$input.text", k=6, out={"text": "memory.context"})
B.op(
    "llm.chat",
    system="You are a helpful assistant. Use memory when relevant.\n\nMemory:\n{{memory.context}}",
    user="\$input.text",
    out={"text": "output.text"},
)
B.op("memory.add", scope="private:chat", text="\$output.text")
B.op("output.text")

G = B.build()
state = run_graph(p, G, input_text="Bonjour")
print(state["output"]["text"])
```

### Minimal example: call a tool, branch on a gate, emit output

```python
from blockbus import Project, Builder, E, run_graph

# Make a temporary project (no LLM needed here)
p = Project.init("./.tmp_blockbus", provider="none")

# Register a tool (BlockBus does NOT own your tools)
def mic_listen(seconds: int) -> dict:
    # placeholder: return a fake “sound level”
    return {"seconds": seconds, "db": 72}

p.tools.register("mic.listen", mic_listen)

B = Builder(name="demo")
listen = B.op("tools.call", name="mic.listen", args={"seconds": 5}, out={"result": "vars.listen"})
gate = B.op("guards.json_parse", text="\$vars.listen", out={"json": "vars.listen_json"})  # example builtin
ok = B.op("output.text")  # no-op; you usually set output.text via out routing

# Wiring (gates are just edge conditions evaluated safely)
B.edge(listen, ok, when=(E.vars.listen_json != None))
G = B.build()

state = run_graph(p, G, input_text="ignored")
print(state.get("vars", {}))
```
