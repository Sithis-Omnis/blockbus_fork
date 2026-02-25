# CLI

- `blockbus init <dir> [--provider openai|ollama|lmstudio|openai_compat]`
- `blockbus secrets set <NAME>`
- `blockbus chat` (uses `circuits/chat.yaml`)
- `blockbus run --circuit <path> --input <text>`
- `blockbus doctor`
- `blockbus doctor --graph --circuit circuits/foo.yaml --craft-plugin-out ./plugins --craft-plugin-name bb_ext`
- `blockbus graph run --graph graphs/foo.json --export --events out.ndjson`
- `blockbus graph doctor --graph graphs/foo.json --craft-local` (stubs) or `--craft-plugin-out ./plugins`
- `blockbus graph doctor --graph graphs/foo.json --autofix` (écrit un graph corrigé)
- `blockbus config get llm.default_profile`
- `blockbus config set llm.profiles.main.model gpt-4.1-mini`
- `blockbus config llm-profiles`
- `blockbus llm create -n router -p ollama -m qwen2.5:7b --base-url http://localhost:11434`
- `blockbus llm list` / `blockbus llm show llm.router` / `blockbus llm set-default writer`
- `blockbus help <topic>`
- `blockbus full-help`
- `blockbus ops list [--json]`
- `blockbus ops spec [<name>] [--out file.json]` (inclut `in_ports/out_ports` si disponibles)
- `blockbus ops doc [--out docs/generated_ops.md]`
- `blockbus ops schema [--out docs/circuit_op_schema.json]` (JSON Schema pour autocomplete YAML)


## UI catalog (for graphical editors)

Export a UI-ready catalog (ops/specs/ui/schemas):

```bash
blockbus catalog export --project . --out ui_catalog.json
```
