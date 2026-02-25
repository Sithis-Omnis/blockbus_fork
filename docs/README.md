# Documentation BlockBus

## Guides

- [00 — Régime 1 vs Régime 2](guide/00_regime_1_vs_2.md)
- [01 — Quickstart](guide/01_quickstart.md)
- [10 — Installation (Linux & Windows)](guide/10_installation.md)
- [02 — Circuit DSL (YAML)](guide/02_circuit_dsl.md)
- [03 — Prompts](guide/03_prompts.md)
- [04 — Memory](guide/04_memory.md)
- [05 — Python API](guide/05_python_api.md)
- [06 — CLI](guide/06_cli.md)
- [07 — Exemples (parallel)](guide/07_parallel_examples.md)
- [07 — Windows](guide/07_windows.md)
- [08 — PVM runtime](guide/08_pvm_runtime.md)
- [09 — Ops & plugins (blocks installables)](guide/09_ops_plugins.md)
- [11 — Blocks (macros UI)](guide/11_blocks_macros.md)
- [12 — Guidelines extensions (ops/tools/schemas/UI)](guide/12_guidelines_extending_ops_tools.md)
- [14 — Profils LLM](guide/14_llm_profiles.md)

## UI

- `ui/no_code_contract_v1.md` — graph wire format + run artifacts
- `ui/catalog_contract_v1.md` — UI palette/catalog JSON export
 (no-code)

- [Contrat no-code (graph.json / events.ndjson / state.json)](ui/no_code_contract_v1.md)
- [Démarrer une UI graphique (ReactFlow/Cytoscape)](ui/ui_graphical_quickstart.md)

## Plugins (détails)

- [Guide plugins (ops/schemas/tools/ui)](plugins/guide.md)

## Legacy

- [Documents legacy (références, non-normatifs)](legacy/README.md)

## Audit (auto-généré)

Ces documents sont générés depuis le code (`src/`) afin d’éviter toute dérive entre docs et implémentation.

- [Index des modules `src/`](audit/src_index.md)
- [Inventaire exhaustif (fonctions/classes/méthodes)](audit/src_inventory.md)
- [Livre noir (définitions sans usage statique)](audit/black_book.md)

## Spécification

- [Kernel + IR (MVP)](kernel_ir_spec.md)
- [Glossaire (termes normatifs)](spec/glossary.md)
- [Message M v1](spec/message_m_v1.md)
- [Ports & Gates v1](spec/ports_gates_v1.md)
- [Events & streaming hooks v1](spec/events_streaming_v1.md)
- [Repair Engine v1](spec/repair_engine_v1.md)
- [Schema packs v1](spec/schema_packs_v1.md)
- [Optional cognitive schemas (ToM)](spec/cog_optional_schemas.md)
- `spec/cognition_meta_spec_v1.yaml` : conventions (working hypothesis)
