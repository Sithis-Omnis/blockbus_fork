# Quickstart

BlockBus provides two equivalent ways to build circuits:

- **Circuit DSL (YAML)**: low-code, editable by non-devs.
- **Python API**: direct composition.

## Project creation (recommended)

```bash
pip install "blockbus[openai]"
blockbus init myproj --provider openai --model gpt-4.1-mini
cd myproj
blockbus secrets set OPENAI_API_KEY
blockbus chat
```

A project contains:
- `blockbus.toml` (provider + memory config)
- `circuits/chat.yaml` (DSL circuit)
- `prompts/chat.prompt` (plain text template)
- `runs/` (traces)

## One-file script (no project)

```python
from blockbus import Stack
from blockbus.adapters import OpenAIAdapter
from blockbus.blocks import llm_prompt, output_text

s = Stack(llm=OpenAIAdapter(model="gpt-4.1-mini")).then(
    llm_prompt("Réponds en français : {{input.text}}")
).then(output_text())

print(s.run_text("Explique BlockBus en 2 phrases."))
```
