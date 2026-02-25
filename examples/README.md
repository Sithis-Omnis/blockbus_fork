# Examples

## Regime 2 (code-first)

- `regime2_builder_basic.py` — build a graph with Builder + gates and run it
- `regime2_driver_ticker.py` — run a graph periodically with TickerDriver
- `regime2_kernel_tom_loop.py` — multi-rôles (router→ToM→writer→critic) + boucle, sans provider externe
- `regime2_psychology_builder.py` — psychologie (toy) : ports + gates + boucle critique/révision

## Regime 1 (YAML)

- `project_chat.py` — run a YAML circuit from a project directory
- `regime1_no_kernel_tom.yaml` — YAML comme *description* portable (à compiler/inspecter)
- `regime1_no_kernel_compile.py` — compile/inspect le YAML ToM en IR (sans exécution)
- `regime1_no_kernel_psych.yaml` — description YAML (psychologie toy)
- `regime1_no_kernel_psych_compile.py` — compile/inspect le YAML psycho (sans exécution)

If you're looking for **agent-like patterns** (system/user prompts, memory, reflexive loops),
see `demo_project/` at the repository root.
