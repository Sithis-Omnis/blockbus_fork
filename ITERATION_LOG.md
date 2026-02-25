# BlockBus — Iteration Log (anti relecture complète)

## Vision (invariants)
- **Compatibilité permanente / greffable** : BlockBus doit pouvoir s’intégrer à des projets existants (ex. LangChain) sans les “posséder”.
- **Le core ne possède pas les providers** : tools/LLMs/humains passent par interfaces, adapters, plugins, et extras optionnels (`blockbus[openai]`, etc.).
- **Deux régimes complémentaires** :
  - **Régime 1** : CLI + circuits YAML (proxy futur d’UI graphe).
  - **Régime 2** : API Python code-first (Builder/Graph/Kernel), runner non obligatoire.
- **Grammaire commune** : **Message M** est la lingua franca (transport + traçabilité), mais **n’est pas obligatoire** partout (le kernel reste générique).
- **Contrats explicites** : `when` = condition d’activation, `gate` = contrat/politique (fail-closed par défaut).
- **Simplicité + projection graphique** : le noyau (IR/kernel/M) doit rester petit, stable, et facilement représentable en graphe.

## Architecture core actuelle (sources of truth)
- `src/blockbus/message.py` — **Message M** (2 couches core/ext, sérialisation)
- `src/blockbus/schemas/core.py` — schémas structurés core (URIs)
- `src/blockbus/ir/graph.py` — **IR Graph** (IRNode/IREdge/CognitiveGraph)
- `src/blockbus/core/kernel.py` — **Kernel** (events, when/gate, boucles/branches via IR)
- `src/blockbus/core/state.py` — **RunState/RunContext** (`state` + alias `env`)
- `src/blockbus/ports.py` — PortSpec minimal (kind/schema)
- `src/blockbus/ops/spec.py` + `src/blockbus/ops/registry.py` — Opspec/registry (contrats I/O, discoverabilité)
- `src/blockbus/circuit/*` — Régime 1 (YAML→IR, runner)
- `docs/kernel_ir_spec.md` + `docs/assistant_prompt.md` — docs noyau

## Conventions
- `when` = **condition d’activation** (timing)
- `gate` = **contrat/politique** (compat/permission/validation), **fail-closed** si non évaluable
- `state` est le nom préféré ; `env` reste un alias de compat
- Ports : `src_port` / `dst_port` sur les arêtes ; validation optionnelle (via gates/opspec)
- Events : dicts avec au minimum `type`, `ts`, et si possible `run_id` (RunContext)

---

## Iterations (append-only)

### Iteration ID: 2026-02-20T23:00 (bootstrap)
**Objectif**
- Créer le référentiel d’itération (`ITERATION_LOG.md`) et fixer les invariants / sources of truth.

**Résumé des changements**
- Ajout du fichier `ITERATION_LOG.md` (header + vision + architecture + conventions + bootstrap).

**Fichiers modifiés**
- `ITERATION_LOG.md`

**Décisions d’architecture**
- Le log est **append-only** : on ne “réécrit pas l’histoire”, on empile des décisions et diffs.

**Compat**
- N/A (bootstrap)

**Tests**
- N/A

**TODO next (priorisé)**
1. Stabiliser Message M v1 (core/ext + sérialisation stable + compat schémas).
2. Définir Ports/Opspec v1 (multi-ports + schema URIs) + validation minimale.
3. Implémenter Gates v1 (port contract + message/schema) + intégration kernel.
4. Standardiser events + hooks de streaming.
5. Docs : régime 1 vs 2 + spec M/ports/gates + assistant prompt à jour.

**Risques / dettes**
- Drift entre docs et code si le log n’est pas maintenu.

### Iteration ID: 2026-02-20T23:40 (v0.3-iter1)
**Objectif**
- Stabiliser Message M v1 (core/ext + sérialisation stable) et livrer Gates v1 + Ports/Opspec v1, sans alourdir le kernel.

**Résumé des changements**
- Message M : sérialisation **core/ext** stabilisée (`by_alias=True` → champ JSON `schema`).
- Schémas : ajout d’un fallback `StructuredUnknown` + `make_structured_any()` pour rester greffable.
- Gates v1 : module dédié `gates.py` (paths/expr/message-schema/port-contract + overrides explicites + fail-closed).
- Kernel : intégration Gates v1 + events enrichis (`run_id`, `step`, `gate_result`).
- Opspec : ports message-level (`in_ports/out_ports` avec schema URIs) ajoutés à `OpSpec`.
- Runtime ops : alignement strict sur schémas core (`memory.op/v1`, `tool.call/v1`, `tool.result/v1`, `error.report/v1`).
- Docs : ajout d’un guide mental model Régime 1 vs 2 + specs `Message M v1` et `Ports & Gates v1`; index docs réparé.

**Fichiers modifiés**
- `ITERATION_LOG.md`
- `src/blockbus/schemas/core.py`
- `src/blockbus/message.py`
- `src/blockbus/gates.py`
- `src/blockbus/core/kernel.py`
- `src/blockbus/core/state.py`
- `src/blockbus/core/__init__.py`
- `src/blockbus/ops/spec.py`
- `src/blockbus/circuit/runtime_execute.py`
- `src/blockbus/catalog.py`
- `src/blockbus/runtime/run.py`
- `src/blockbus/circuit/compile.py`
- `src/blockbus/ir/graph.py`
- `src/blockbus/dsl/builder.py`
- `README.md`
- `docs/README.md`
- `docs/kernel_ir_spec.md`
- `docs/assistant_prompt.md`
- `docs/guide/00_regime_1_vs_2.md`
- `docs/spec/message_m_v1.md`
- `docs/spec/ports_gates_v1.md`

**Décisions d’architecture (pourquoi)**
- Les gates sont **un module séparé** (et non du code ad hoc dans le kernel) → surface stable + testable.
- Le core accepte des schémas inconnus via `StructuredUnknown` → compatibilité permanente.
- Ports v1 restent **optionnels** : utiles pour validation/contrats, sans imposer un modèle “agent builder”.
- Events restent des dicts (pas de classe Event) → streaming/projection graphe sans complexité.

**Compat**
- `state=` est désormais le param préféré ; `env=` reste supporté (alias).
- `IRNode(opcode=...)` et `IREdge(condition=...)` restent acceptés (alias legacy).
- Les traces structurées utilisent `schema` (alias JSON) ; le code Python continue d’exposer `schema_uri`.

**Tests**
- `python -m pytest -q` → **OK** (6 passed)

**TODO next (priorisé)**
1. Port contracts : décider d’un resolver minimal pour les builtins (specs internes ou fallback doc).
2. Streaming : définir 2–3 events de streaming canonique (`llm.stream.delta`, `kernel.stream.progress`) + exemples.
3. Regime 2 : exemple “multi-rôles” (writer/reviewer/router) en pur Builder/Graph.
4. CLI : commande `blockbus ops list/spec` (export JSON des OpSpec + ports).

**Risques / dettes**
- Les builtins n’ont pas encore de `OpSpec.in_ports/out_ports` déclarés → `port_contract(opspec)` peut nécessiter `on_missing: allow`.
- Divergence possible entre docs/spec et conventions YAML si on ne verrouille pas quelques exemples de référence.
- `StructuredUnknown` facilite l’extension mais nécessite une discipline de noms d’URIs côté plugins.

**Delivery artifacts**
- ZIP: `blockbus_rp.zip` (sha256: 405cc5c642c3092d0d6e39914d991a622db82ebfe2adcdff9b335814961c8b71)

**Delivery artifacts (final)**
- ZIP: `blockbus_rp.zip` (sha256: e8cfbcbcf9c2f7566655d1256f4fa42a7b13dddd928743269f3465aeee77082b)

### Iteration ID: 2026-02-20T23:55 (v0.3-iter1-hotfix)
**Objectif**
- Rendre `gate: message/schema` réellement utilisable même quand les ops retournent des dicts.

**Résumé des changements**
- Runtime : `_trace_message()` conserve `state._bb.last_message` (dernier `Message` structuré émis).
- Gates : `message/schema` lit prioritairement `_bb.last_message` (fallback `_bb.last.result`).

**Fichiers modifiés**
- `src/blockbus/circuit/runtime_execute.py`
- `src/blockbus/gates.py`
- `ITERATION_LOG.md`

**Compat**
- Aucun breaking change (ajout de `_bb.last_message` seulement).

**Tests**
- `python -m pytest -q` → **OK**

**TODO next**
- Documenter `_bb.last_message` comme convention de runtime pour gates.

### Iteration ID: 2026-02-21T01:20 (v0.3-iter2)
**Objectif**
- Améliorer l’inspection des ops (CLI + docs) et poser un “plancher streaming” (events) sans alourdir le core.
- Ajouter un exemple psychologie (Régime 2) + un YAML descriptif compilable (Régime 1 sans kernel) pour garder les régimes synchronisés.

**Résumé des changements**
- CLI: `blockbus ops list` enrichi + option `--json`.
- Docs ops: ajout de la notion de **ports** (message-level contracts) + usage avec `gate: port_contract`.
- Docs CLI: ajout des sous-commandes `ops spec/doc/schema`.
- Events: ajout d’une spec `Events & streaming hooks v1` (dicts canonisés + types noyau + conventions streaming).
- Runtime: `run_graph(..., event_sink=...)` pour brancher un sink facilement (SSE/Websocket/log).
- Schémas cognitifs optionnels: `schemas/cog.py` (`cog.tom_profile/v1`, `cog.reflexive_note/v1`) + doc d’opt-in.
- Exemples:
  - `examples/regime2_psychology_builder.py` + `examples/regime2_psychology_ops.py` (psychologie toy: ports + gates + boucle critique/révision)
  - `examples/regime1_no_kernel_psych.yaml` + `examples/regime1_no_kernel_psych_compile.py` (YAML descriptif compilable/inspectable)

**Fichiers modifiés**
- `src/blockbus/cli.py`
- `src/blockbus/_docs/09_ops_plugins.md`
- `docs/guide/06_cli.md`
- `docs/spec/events_streaming_v1.md` (nouveau)
- `docs/spec/cog_optional_schemas.md` (nouveau)
- `docs/README.md`
- `src/blockbus/runtime/run.py`
- `src/blockbus/schemas/cog.py` (nouveau)
- `src/blockbus/schemas/__init__.py`
- `examples/__init__.py` (nouveau)
- `examples/regime2_psychology_ops.py` (nouveau)
- `examples/regime2_psychology_builder.py` (nouveau)
- `examples/regime1_no_kernel_psych.yaml` (nouveau)
- `examples/regime1_no_kernel_psych_compile.py` (nouveau)
- `examples/README.md`
- `ITERATION_LOG.md`

**Décisions d’architecture (pourquoi)**
- Les schémas `cog.*` restent **optionnels** (non auto-registrés dans `SchemaRegistry`) : compat permanente + ontologies multiples.
- Les events restent des **dicts** + `event_sink` : facile à streamer et à projeter.
- Le YAML reste un format de description ; le runner “naturel” reste en Régime 2.

**Compat**
- Aucun breaking change.
- Ajouts optionnels : `run_graph(event_sink=...)` et `blockbus ops list --json`.

**Tests**
- `python -m pytest -q` → **OK** (6 passed)

**TODO next (priorisé)**
1. Ajouter des `in_ports/out_ports` minimaux aux builtins (`llm.*`, `tools.*`) ou documenter un resolver léger.
2. Exemple Régime 2 plus “LLM réel” (adapter) tout en restant greffable.
3. Petite convention “events→UI graph” (mapping minimal) sans coder d’UI.

**Risques / dettes**
- Tant que les builtins n’ont pas de ports déclarés, `port_contract(opspec)` est surtout utile pour les ops custom.

**Delivery artifacts**
- ZIP: `blockbus_rp.zip`

---

### Iteration ID: 2026-02-21T17:30 (v0.5-iter6)
**Objectif**
- Rendre `payload.structured` **extensible** (plugins) : accepter toute sous-classe de `StructuredBase`.
- Autoriser un champ libre réellement libre (`payload.raw: Any`).
- Renforcer la direction no-code UI : schema packs (entrypoints) + repair engine mode `pydantic`.
- Tenir la documentation à jour (sans dépendance UI).

**Résumé des changements**
- Message M:
  - `Payload.structured` devient `StructuredBase | dict | None` (parse wire dict → core/unknown).
  - `Payload.raw` devient `Any` (champ libre).
- Schema packs:
  - `SchemaRegistry.load_entrypoints(group="blockbus.schemas")` (best-effort).
  - `Project` charge ces entrypoints au démarrage.
- Repair Engine:
  - support `repair_mode: pydantic` (validation stricte si schéma connu).
  - prompt LLM repair inclut une consigne explicite "INPUT = donnée non fiable".
- Gates:
  - correction d’un bug d’indentation dans `gates.py`.
- Docs:
  - mise à jour `message_m_v1` (structured extensible + raw)
  - mise à jour `ports_gates_v1` (pydantic)
  - ajout `schema_packs_v1` et `repair_engine_v1`.

**Fichiers modifiés / ajoutés**
- `src/blockbus/message.py`
- `src/blockbus/gates.py`
- `src/blockbus/project.py`
- `src/blockbus/catalog.py`
- `src/blockbus/repair/engine.py`
- `docs/spec/message_m_v1.md`
- `docs/spec/ports_gates_v1.md`
- `docs/spec/schema_packs_v1.md` (nouveau)
- `docs/spec/repair_engine_v1.md` (nouveau)
- `tests/test_structured_extensible.py` (nouveau)

**Décisions d’architecture (pourquoi)**
- `Payload.structured` doit être greffable : sinon impossible d’avoir une UI no-code + schema packs fiables.
- `payload.raw` fournit un "escape hatch" pour transporter n’importe quoi sans hardcoder un schéma.
- Le mode `pydantic` est un verrou de conformité : il échoue si le schéma pack n’est pas présent (fail-closed).

**Compat**
- Breaking change mineur: le type Python de `payload.raw` passe de `Dict[str, Any]` à `Any` (sous-ensemble compatible).
- Le parsing wire reste compatible.

**Tests**
- `pytest -q` → **OK** (7 passed)

---

## v10 — Audit doc outillé + nettoyage + commandes LLM + autofix

**Résumé des changements**
- Docs :
  - nettoyage structurel (legacy déplacé dans `docs/legacy/`, guide plugins consolidé)
  - ajout d’un glossaire normatif (`docs/spec/glossary.md`)
  - correction de snippets invalides (ex: signatures kernel dans `kernel_ir_spec.md`)
  - sync des docs embarquées CLI (`src/blockbus/_docs`) avec `docs/guide` (plus de drift)
- Tests :
  - ajout d’un audit automatisé de docs (liens internes, commandes CLI, snippets Python, imports, symboles backticked)
  - ajout d’un test qui empêche le drift `_docs` vs `docs/guide`
- CLI :
  - ajout du groupe `blockbus llm` (create/list/show/delete/set-default) pour gérer les profils LLM
  - ajout d’un mode `--autofix` sur `blockbus doctor` et `blockbus graph doctor` (remplit les ports quand non ambigu, optionnellement ajoute un gate port_contract)
- IR :
  - ajout `blockbus.ir.autofix` (helpers conservateurs)

**Fichiers modifiés / ajoutés**
- `tests/test_docs_integrity.py` (nouveau)
- `tests/test_builtin_docs_synced.py` (nouveau)
- `docs/spec/glossary.md` (nouveau)
- `docs/guide/09_ops_plugins.md` (nouveau)
- `docs/legacy/*` (nouveau dossier; legacy déplacé)
- `src/blockbus/ir/autofix.py` (nouveau)
- `src/blockbus/cli.py` (llm subcommands + doctor autofix)

**Décisions d’architecture**
- La doc devient une surface “testée” : pas de snippets cassés, pas de commandes inexistantes.
- L’UI reste optionnelle : on supprime la redondance, mais on conserve `_docs` pour l’aide CLI.
- `autofix` reste conservateur et opt-in : pas d’invention d’ops, uniquement metadata quand non ambigu.

**Tests**
- `pytest -q` → **OK** (13 passed)

# Iteration v12 — Audit source (fonction par fonction) + Livre noir + tests

**Objectif**
- Référencer **tous** les fichiers `src/**/*.py` et inventorier **toutes** les définitions (classes/fonctions/méthodes).
- Détecter les définitions potentiellement non utilisées sans les supprimer (“livre noir”).
- Garder la documentation factuelle via génération depuis le code + tests.

**Changements**
- Ajout d’un générateur d’inventaire : `scripts/doc_inventory.py`
  - génère `docs/audit/src_index.md` (index de modules)
  - génère `docs/audit/src_inventory.md` (inventaire exhaustif)
  - génère `docs/audit/black_book.md` (liste + détails + extraits)
  - génère `docs/audit/src_inventory.json` (sortie machine)
- Ajout d’un test : `tests/test_docs_src_inventory.py`
  - échoue si un fichier `src/**/*.py` n’est pas listé dans `docs/audit/src_index.md`
- Mise à jour : `docs/README.md` référence la section Audit.

**Note**
- Le “livre noir” est basé sur un scan statique (best-effort). Certains éléments peuvent être utilisés dynamiquement (plugins, frameworks, typing-only). Ils sont **conservés** et marqués pour revue humaine.

**Tests**
- `pytest -q` → **OK** (14 passed)


## v14
- Unified built-in op execution via OperatorRegistry (built-ins registered with origin=builtin).
- Added UI catalog export: `blockbus catalog export` and `build_ui_catalog()`.
- Updated runtime_execute built-ins to accept merged params (YAML in:/out: handled in _op_custom).
- Added SchemaRegistry.list_uris().
- Updated docs UI catalog contract.

## v15
- Ajout d'un prototype UI ReactFlow optionnel dans `ui/` (éditeur graph.json + layout.json + import ui_catalog.json + export commande run)
- Docs UI mises à jour (ui_graphical_quickstart)
- .gitignore: ignore ui/node_modules et dist

## v16
- UI : clean/reset, undo/redo, nodes lisibles, tooltips + aide au survol
- UI : params préremplis depuis inputs_schema + bouton "Préremplir"
- UI : styles par catégorie éditables + page "Projet" (LLM profiles + variables)
- Workspace export/import complet (graph+layout+ui_prefs)

## v17
- UI : formulaires params générés depuis inputs_schema (sync avec JSON)
- UI : viewer d’exécution events.ndjson (replay + highlight)
- UI : ui_catalog.default.json chargé automatiquement
- Docs : revue auto-générée du catalog par défaut

## v18
- Gates : enrichissement `in_ports` (built-ins) pour permettre des gates `port_contract` utiles (memory.add, guards.json_parse, output.text, etc.)
- UI : auto-ajout d’une gate `port_contract` lors de la création d’une edge quand les ports/schemas sont compatibles
- UI : bouton "Auto-gate port_contract" sur une edge existante
- UI : correction commande run exportée (cohérence run_id / artefacts)
- Dev-only : ajout d'une Dev API (`blockbus ui dev-api --allow-run`) + option "Run now" dans l’onglet Run (avec checkbox DEV)

## v19
- Specs : ajout `docs/spec/message_bundle_v1.md`, `docs/spec/gate_io_v1.md`, `docs/spec/tool_spec_v1.md`
- Runtime : `MessageBundle` best-effort dans `env['_bb']` (`last_messages`, `last_by_port`, `primary_port`)
- Runtime : `tools.call` publie désormais **deux messages** quand possible :
  - `out.result` = wrapper stable `tool.result/v1` (toujours)
  - `out` = message typé d'après `ToolSpec.outputs` (sinon wrapper)
- Gates : support selectors `input`/`inputs` (ports/bundle) + `mode:any|all` + `set_primary:matched`
- Tools : ajout d’un registre de ToolSpec best-effort (`ToolHub.get_spec`) + décorateurs `@tool/@input_/@output` (`src/blockbus/toolspec.py`)
- Project : support `[tools].modules` dans `blockbus.toml` + import auto au chargement + copie des tools globaux enregistrés
- Builtins : `tools.call` expose maintenant `out` (typed ou wrapper) et `out.result` (wrapper)

## v20
- UI : handles/ports dynamiques (ReactFlow `sourceHandle/targetHandle` → `src_port/dst_port`), avec auto-port_contract port-aware
- UI : `tools.call` expose automatiquement `out`, `out.result` et `out.<name>` selon la ToolSpec du tool sélectionné (catalog inclut désormais les ToolSpecs)
- Tools : ToolSpec hybride best-effort (snapshot JSON Schema depuis type hints quand absent)
- Project : support des **Tool Profiles** dans `blockbus.toml` (`[tools.profiles.*]`) + UI “Projet → Tools profiles” (édition avec confirmation)
- Runtime : `tools.call` accepte `profile` et merge `profile.state` comme defaults ; publication multi-outputs via MessageBundle (`out`, `out.result`, `out.<name>`)
- Docs : ajout `docs/spec/tool_profiles_v1.md` + mise à jour specs bundle/gates/tools

## v21-A
- UI : **Auto-wire** (best-effort) lors de la création d’edges (préremplissage `out`, `from_env`, `user_prompt`, etc.)
- UI : suggestion d’insertion d’un **transducer** 1-hop si ports incompatibles (confirmation)
- Runtime : ajout d’un op builtin `transduce.to_text` (extraction text depuis MessageBundle) + catégorie UI `Transducers`
- Runtime : text-ops (prompt.load/compose/edit) tracent désormais `data.text/v1` (schema d’extension) pour rendre les contrats portables
- Runtime : `memory.search` publie aussi une vue texte `out.text` (`data.text/v1`) sans changer le primaire `memory.op/v1`
- Fix : `tools.call` n’ajoute plus de champs extra au schéma strict `tool.result/v1` (diagnostics déplacés dans `result._bb`)
- UI : ToolProfiles : diff + confirmation avant application (préview des chemins modifiés)

## v21-B1
- Kernel : ajout `edge_strategy` (`first` par défaut, `all` pour fan-out) avec scheduler FIFO déterministe.
- Kernel : émission de `kernel.edge.fired` (canonique) + alias legacy `kernel.edge.fire`.
- CLI : options `--edge-strategy {first|all}` sur `blockbus run` et `blockbus graph run`.
- Dev API : `/api/dev/run` accepte `edge_strategy`.
- UI : le viewer accepte maintenant `kernel.edge.fire` (anciens logs) en plus de `kernel.edge.fired`.
- Docs : ajout `docs/spec/kernel_scheduler_v1.md` + mise à jour `events_streaming_v1.md`.

## v21-B2
- Gates : ajout `ingress.join` (fan-in minimal) — collecte des Message M dans `state._bb.ingress[group].slots[slot]` et bloque tant que `require` n'est pas satisfait.
- Runtime : ajout de l'op builtin `ingress.merge_text` — merge des vues texte des slots ingress → `data.text/v1` + (option) `output.text`, puis purge du buffer.
- Exemples : ajout `examples/projects/join_merge/graph.json` (fan-out + join + merge).
- Tests : ajout `tests/test_ingress_join_merge.py`.
- Docs : ajout `docs/spec/ingress_gates_v1.md`.


### v22

- UI: transducer insertion multi-hop (BFS depth<=2) + auto-wire amélioré selon srcPort (out.result / out.<name>).
- Runtime: `transduce.parse_json` + ToolSpec-based typed outputs exposed as top-level return keys in `tools.call`.
- Docs: update transducers spec to document multi-hop + parse_json.
- Tests: add `test_transducers_v22.py`.

## v23-A.1 + v23-A.2 (UI assistant)

- UI : ajout d’un dialog **Suggest edges** (scope: from selected / to selected / all pairs).
- Suggestions basées sur : `in_ports/out_ports`, ToolSpec.outputs (`tools.call`), et transducers (<=2 hops).
- Application : ajoute edges + gates `port_contract` (auto) et insère des transducers si nécessaire.
- Auto-wire : règles étendues (prompt.compose parts env, prompt.edit/save from_env, memory.*_search.query, transduce.*.input).
- `onConnect` : proposition d’insertion de **chaîne** de transducers quand aucun contrat direct.
- Doc : `docs/spec/ui_suggest_edges_v1.md`.

## v23-A.3 + v23-A.4 (UI explain + batch apply, CLI doctor links)

- UI : Suggest edges ajoute filtres (direct only / max chain / category dst), sélection multiple + “Apply selection”, et un texte **Reason** (schemas overlap / chaîne choisie).
- UI : fix collision ids lors d’insertion de transducers (allocId random suffix) pour les batch applies.
- CLI : `blockbus graph doctor` supporte `--suggest-links` (liste de liens compatibles) + `--autofix-links` (insertion safe edges/transducers) + doc `docs/spec/graph_doctor_links_v1.md`.
- IR : ajout `src/blockbus/ir/link_suggest.py` (suggest/apply links) + test dédié.


## v23-A.5 (UI normal/expert + dry-run + atomic batch)

- UI : “Suggest edges” ajoute un **mode Normal** (aucune gate ajoutée) et un **mode Expert** (gates `port_contract` auto).
- UI : ajout d’un **dry-run preview** (résumé nodes/edges/gates + safety limit) avant application.
- Application batch : devient **atomique** (compute snapshot puis `hist.push`) → Undo/Redo rollback complet.
- Doc : update `docs/spec/ui_suggest_edges_v1.md`.


## v26 (UI sans npm + désinstalleur npmrc)

- CLI : ajout `blockbus ui serve` (serve UI statique + /api/dev/* sur le même port, sans Node/NPM).
- UI dist : bundle Vite copié dans `src/blockbus/ui/static/` pour usage end-user.
- CLI : ajout `blockbus ui npm-uninstall` (détecte un registry npm interne dans `.npmrc` et propose une remise à zéro, avec backup).
- Docs : README mis à jour (instructions UI sans npm) + `docs/audit/src_index.md` complété.

## v27 (installer + UI serve/up)

- Installer intégré au repo (`scripts/installer/`) : `install_blockbus.py` (stdlib-only, PyInstaller-friendly) + wrappers `.sh` / `.ps1`.
- Backward compat : anciens scripts `scripts/install_linux.sh` et `scripts/install_windows.ps1` délèguent vers le nouvel installer.
- CLI : `blockbus ui serve --open` (ouvre le navigateur best-effort).
- CLI : `blockbus up` (UI statique + Dev API sur le même port, sans npm; `--allow-run` activable).

## v28-A (happy path no-code + inspection)

### Runtime / Ops
- **Nouveau builtin** `input.user_text` (atomique) : écrit `env.input.text`, appelle `normalize_input(env)`, trace un Message M primaire `data.text/v1` sur `out`.
- **Nouveau builtin** `debug.tap` (intercalable / pass-through) : sélectionne `primary|port:<name>|schema:<uri>|env:<dotted>`, affiche `text|wire|payload.<path>`, émet un event `debug.tap`, et **restaure** `_bb.last_message`.

### UI (Regime 1)
- **Templates** (boutons) qui génèrent un **graph** (pas de node composite) :
  - Minimal LLM : `input.user_text → llm.chat → output.text`
  - Chat + mémoire : `input.user_text → memory.search → llm.chat → memory.add → output.text`
  - Vector (LT) : `input.user_text → memory.embed_search → llm.chat → memory.embed_add → output.text` (+ snippet TOML à copier)
- **Mode Simple / Expert** : Simple masque le JSON brut mais montre tous les champs via SchemaForm; Expert expose le textarea JSON.
- **Out bindings éditables** par node (param d’op, pas une gate) : UI “Out bindings” + reset defaults.
- **Viewer run** : panneau taps (liste `debug.tap`) + output du dernier run.
- Dev run : base URL vide ⇒ utilise l’origin courant (happy path avec `blockbus up`).

### CLI / Onboarding
- `blockbus llm test` : ping d’un profil (ollama/lmstudio/openai_compat) + hints guidées.
- `blockbus chat --circuit --profile` : REPL, 1 run par tour, configurable.
- `blockbus quickstart` : chemin heureux (local LLM + UI + run + export).

### Docs
- `docs/guide/01_quickstart_local_llm.md` : Ollama + LM Studio pas-à-pas.
- `docs/guide/blocks_llm_memory_prompt.md` : liste des blocs prompt/llm/memory + `input.user_text` + `debug.tap` (inputs/outputs/effets).

### Tests
- Ajout tests v28-A : `input.user_text` (trace `data.text/v1`) + `debug.tap` (pass-through + event).

### Packaging
- Regénération `ui/public/ui_catalog.default.json`.
- Build UI (`npm run build`) et copie de `ui/dist` vers `src/blockbus/ui/static/`.

## v28-B (macros Blocks + output.text op + reset/inherit UX)

### Runtime / Ops
- `output.text` devient une **op builtin** (plus de no-op implicite) : extrait du texte depuis Message M (ou source sélectionnée), écrit `env.output.text`, et émet un event `output.text`.
- Ajout du support des **Blocks (macros UI)** côté runtime : expansion des nodes `block.use` en sous-graphes avant exécution (`src/blockbus/macroblocks.py`).

### UI
- Ajout d’un registre **Blocks** (macros) : création depuis une sélection, palette Blocks, édition (vue block) et export/import via `blocks.json`.
- Amélioration “Simple mode” : champs optionnels gèrent proprement l’**héritage** (numériques + bool tri-state).
- Bouton **Reset overrides** sur les nodes (UI-only) via `reset_keys` pour revenir aux paramètres hérités (profil/projet).

### CLI / Run
- Expansion best-effort des Blocks pour les runs CLI et `/api/dev/run` (payload.blocks + fichiers projet `.blockbus/blocks.json`, `blocks.json`, `blocks/*.json`).

### Docs
- Nouveau guide : `docs/guide/11_blocks_macros.md`.

### Packaging
- UI rebuild + copie `ui/dist` → `src/blockbus/ui/static/`.

## v28-C1 (IR validate + guidelines extensions + préflight UI)

### IR / Validation
- Nouveau module `src/blockbus/ir/validate.py` : `validate_graph(...)` + `GraphIssue` (préflight conservateur : structure, ops inconnues, compat ports, gates inconnues, doctrine fan-in).
- Export de `validate_graph` via `src/blockbus/ir/__init__.py`.

### CLI
- Nouvelle commande : `blockbus graph validate --graph graph.json [--strict] [--no-suggest]`.
- Sortie JSON par défaut, exit code 2 si erreurs.

### Dev API + UI
- `/api/dev/run` exécute un **préflight validate** et refuse le run si des erreurs sont détectées (fail-safe).
- L’UI affiche les issues (panel "Préflight") sur succès/échec.

### Docs
- Nouveau guide : `docs/guide/12_guidelines_extending_ops_tools.md` (guidelines pour ajouter ops/tools/schemas/UI + positionnement PVM-lite).

### Audit docs auto-générées
- Regénération `docs/audit/*` via `python scripts/doc_inventory.py` (nouveau module listé, inventaire à jour).

## v28-C2 (packs identity/lock/policy + UI project catalog endpoints)

### Packs / Plugins
- Ajout `src/blockbus/packs/identity.py` : index dist→entrypoints + résolution `canonical_key()`.
- Fix `resolve_alias()` (builtin alias) : ne fabrique plus un faux `plugin_id` (renvoie `plugin_id=None`).
- Ajout `src/blockbus/packs/lock.py` : `load_lock/save_lock/normalize_lock/freeze_lock`.
- `packs install` écrit désormais le lock **par clé canonique** (préférence dist name) et allowliste la dist.
- `packs list/enable/disable/verify` basculent sur la vue canonique (dist) et restent tolérants aux tokens anciens.
- Nouvelles commandes :
  - `blockbus packs lock normalize`
  - `blockbus packs lock freeze`
  - `blockbus packs allow-normalize`
- Ajout `src/blockbus/packs/policy.py` : politique capabilities best-effort (warn/strict) appliquée au chargement via `Project.load`.

### UI (overlay)
- Nouveaux endpoints (dev_api + serve_ui) :
  - `GET /api/dev/catalog` : catalogue réel du projet (plugins inclus) + defaults
  - `GET /api/dev/project` : defaults projet (profils LLM/tools/plugins) sans secrets
- Ajout `src/blockbus/ui/catalog_defaults.py` (payload de defaults safe).
- `src/blockbus/ui/serve.py` aligné sur dev_api : expansion macros blocks + préflight validate + issues dans réponse.
- Frontend : l’UI tente `GET /api/dev/catalog` au démarrage (fallback sur `ui_catalog.default.json`).
- Prefill UX : template params pour `llm.*` préremplis (profile/temp/max_tokens/json_mode) depuis les defaults projet.

### Docs
- `docs/guide/13_packs_plugins_security.md`
- `docs/guide/14_ui_project_catalog_endpoints.md`

### Tests
- `tests/test_packs_identity_lock.py`
- `tests/test_ui_project_defaults.py`

## v28-C3 (LLM profile system + ui.hints/v1 + gates warn + RepairEngine hardening)

### LLM profiles
- `LLMProfile` enrichi :
  - `system` (prompt par défaut)
  - `json_mode_default` (fallback si `params.json_mode` absent)
  - support `system_file` (résolu au chargement)
- `llm.chat` : injection de `profile.system` **uniquement** en mode convenience (pas de `messages[]` et pas de `system/developer/machine` fourni).
- `llm.prompt` et `llm.chat` : `json_mode` hérite de `profile.json_mode_default` quand `params.json_mode` est absent.
- Traçage `llm.output/v1` aligné : channel `out` + primary (bundle `_bb.last_by_port["out"]`).

### UI hints (versionnés)
- Nouveau module : `src/blockbus/ui/hints.py` → payload `ui.hints/v1`.
- `/api/dev/catalog` renvoie désormais : `{catalog, project_defaults, ui_hints}`.
- Frontend : support `allowedKeys` pour le mode simple (affiche les champs essentiels via hints).

### Gates / ports
- `port_contract` : support réel de `mode="warn"` (fail-open explicite + event `gate.warn.port_contract`).
- `link_suggest.apply_link_suggestions` : en mode *sans gates*, autowire `params.input=<src_port>` sur le 1er transducer de la chaîne (évite les cas `tools.call out.result` → transducers).
- Policy projet pour repair LLM : `[repair]` dans `blockbus.toml` (fail-closed, allowlist schemas).

### RepairEngine
- Fix branche LLM (bug `src.meta`): conservation correcte des meta/epistemic/privacy du message original.
- Snapshot redacted + cap `max_input_chars`.
- Prompt LLM durci (JSON dict only, pas de champs extra).

### Docs
- Mise à jour : `docs/guide/14_llm_profiles.md` (system/system_file/json_mode_default).
- Nouveau : `docs/guide/15_ui_hints.md`.
- Enrichissement : `docs/guide/12_guidelines_extending_ops_tools.md` (modules + packs + UI).


## v28-D1 (Provenance + catalog enrichment)

### Provenance (who provides what)
- Nouveau module : `src/blockbus/packs/provenance.py`
  - `OriginRef` (dist/group/ep_name)
  - `build_provenance_index(project)` → index `dist -> {ops/tools/schemas/ui}` (trié, best-effort).

### Registries enrichis (metadata only)
- `OperatorRegistry` :
  - `OpMeta` enrichi : `origin_dist`, `origin_group`, `origin_ep_name`.
  - `origin_context(...)` pour attribuer automatiquement la provenance aux hooks d’entrypoints.
  - `load_entrypoints()` renseigne la provenance via `ep.dist.name` + group + `ep.name`.
  - Builtins marqués : `origin_dist="blockbus"`, `origin_group="builtin"`.
- `SchemaRegistry` : provenance stockée par `schema_uri` + `origin_context()`.
- `ToolHub` : provenance des tools locaux + attribution best-effort des tools providers via provenance du provider.
- `UIRegistry` : provenance des UI metadata (sans toucher au schéma strict `BlockUIMeta`).

### Catalog UI / API
- `build_ui_catalog()` enrichi :
  - `ops[]` : `origin_kind` (legacy) + `origin` (objet dist/group/ep_name).
  - `tools[]` : `origin`.
  - `schemas[]` : désormais liste d’objets `{uri, origin}`.
  - `ui` (si présent) : injection `ui.origin` dans le dict sérialisé (best-effort).
  - `catalog_version: 2`.

### CLI
- Nouvelle commande : `blockbus packs provenance` (résumé ou JSON)
- Optionnel : `blockbus catalog provenance` (inspection provenance)

### Docs
- Nouveau guide : `docs/guide/17_provenance.md`

### Tests
- Nouveau test : `tests/test_provenance_catalog.py` (origin dist/group/ep_name exposé dans le catalog)


## v28-D2 (Views + transduce.extract + output.json)

### Views first-class (schemas)
- Ajout de schémas core (stricts) :
  - `data.text/v1` : `{text: string}`
  - `data.json/v1` : `{value: any}` + champs optionnels `ok`/`error` (compat `transduce.parse_json`).
- Enregistrement dans :
  - `src/blockbus/schemas/core.py` (`SCHEMA_MODELS`, unions)
  - `SchemaRegistry._register_core()` (catalog/UI).

### Nouveau transducer : `transduce.extract`
- Builtin op (MessageBundle → view) :
  - extraction via chemin sûr `a.b.items[0].x` (dict/list uniquement, pas d'attr/code).
  - projection vers `data.text/v1` ou `data.json/v1`.
  - `set_primary` (default true) + event `transduce.extract` (inspection UI).

### Nouveau sink : `output.json`
- Builtin op pass-through :
  - écrit `env.output.json` (et émet `output.json`).
  - `select` comme `output.text` (primary/port/schema/env).
  - `overwrite` (default false).
  - best-effort conversion JSON + cap de taille.

### Robustesse `transduce.parse_json`
- Correction : émission correcte de `error.report/v1` (champ `error_code` requis).
- Ajout d’un cap taille pour éviter des parses JSON pathologiques.

### UI (Régime 1)
- Dev-run : ajout d’un panneau **Output JSON** (pretty print + copy + clear).
- Auto-wire : prise en charge de `output.json` (comme `output.text`).
- Dev API : renvoie `output_json` (en plus de `output`).

### Link suggest (faible risque)
- Ajout d’un champ `reason` aux suggestions (overlap / chain) pour expliquer le choix.

### Docs
- Nouveau guide : `docs/guide/18_views_extract_outputjson.md`

### Tests
- Nouveau fichier : `tests/test_views_extract_outputjson.py`
  - `transduce.extract` (text/json)
  - `output.json` (overwrite + pass-through)
  - `transduce.parse_json` (error.report/v1)


## v28-D3 (tools.batch)

### Nouveau builtin op : `tools.batch`
- Ajout d’un op **compositionnel** pour appeler plusieurs tools via `ToolHub` sans introduire de capacité propriétaire.
- Paramètres principaux :
  - `calls: [{name,args,profile?,id?}]`
  - `mode: sequential|parallel` (défaut sequential), `parallel` capé (1..8)
  - `stop_on_error` (si true, force le mode sequential)
  - `emit_per_item` (trace `tool.call/v1` + `tool.result/v1` par item)
  - `aggregate` + `set_primary` (agrégat `data.json/v1` sur `out`)
  - `select_result_path` (résumé d’un champ du payload `tool.result/v1`)

### Trace / sorties
- Par item :
  - `out.call.<id>` + `out.call` (dernier)
  - `out.result.<id>` + `out.result` (dernier)
- Agrégat : `data.json/v1` sur `out` avec `{ok,count,items}`.

### UI
- Palette builtin : ajout `tools.batch` (catégorie Tools).
- UI hints : ajout de clés essential/advanced pour `tools.batch`.

### Docs
- Nouveau guide : `docs/guide/19_tools_batch.md`

### Tests
- Nouveau fichier : `tests/test_tools_batch.py`
  - agrégation + tracing
  - `stop_on_error`
  - mode parallel (ordre stable)
  - intégration avec `output.json`


## v28-D4 (link_suggest scoring + explainability)

### link_suggest : scoring plus qualitatif (déterministe)
- Remplacement du choix "premier chemin BFS" par une **énumération** des chaînes de transduction (≤2 hops) + sélection du meilleur score.
- Règles de scoring (minimal, stable) :
  - overlap direct > chaîne 1 hop > chaîne 2 hops
  - pénaliser les conversions lossy (`transduce.parse_json`, et encore plus `to_text -> parse_json`)
  - bonus quand la chaîne se termine sur une vue core (`data.json/v1` / `data.text/v1`)
  - préférence explicite pour `transduce.extract(as=data.json/v1)` quand applicable

### Raisons (reason) améliorées
- Les suggestions incluent désormais une `reason` courte et stable expliquant *pourquoi* la chaîne est choisie.
- Le CLI `graph doctor` expose `reason` dans `report["link_suggestions"]`.

### apply_link_suggestions : mini résumé d’édits (sans Patch system)
- Retour enrichi (backward compatible) :
  - `created_nodes`, `created_edges`, `notes`
- Correction importante : lorsqu’un lien suggéré utilise `transduce.extract` pour satisfaire `data.json/v1`, l’op inséré est paramétré `as=data.json/v1` (sinon mismatch silencieux).

### Docs
- Nouveau guide : `docs/guide/20_link_suggest_scoring.md`

### Tests
- Nouveau fichier : `tests/test_link_suggest_scoring_v28d4.py`
  - ranking : préférer `transduce.extract` vers `data.json/v1`
  - présence de `reason`
  - stabilité no-gate (autowire `input=out.result`) + param `as=data.json/v1`
  - présence du résumé `created_nodes/created_edges`


## v28-D5 (pack officiel: blockbus-fs — capability filesystem)

### Objectif
Ajouter un pack **filesystem** à fort levier (ETL local, workflows fichiers) **sans polluer le core** :
- tout passe par `tools.call` / `tools.batch` (ToolHub)
- provenance/lock/allow restent basés sur l'identité canonique (dist name)
- defaults fail-closed : sandbox + caps

### Nouveau pack : `packs/blockbus-fs/`
Distribution installable (editable) :
- `pip install -e packs/blockbus-fs`

Entrypoints :
- `blockbus.pack: fs -> blockbus_fs.manifest:get_manifest`
- `blockbus.tools: fs -> blockbus_fs.tools:register_tools` (retourne un ToolProvider)

Capabilités déclarées :
- `capabilities = ["filesystem"]`

Aliases (pack manifest + builtin registry) :
- `fs`, `blockbus-fs`

### Tools fournis (API stable)
- `fs.read_text(path, encoding="utf-8", max_bytes=1_000_000)`
- `fs.write_text(path, text, encoding="utf-8", overwrite=false)`
- `fs.glob(pattern, max_items=500)`
- `fs.read_json(path, max_bytes=1_000_000)`
- `fs.write_json(path, value, indent=2, overwrite=false)`

Tous les outputs sont **JSON-serializable** et best-effort (pas d'exception : `ok=false` + `error{code,message}`).

### Modèle de sécurité (sandbox)
Par défaut :
- sandbox root = **cwd** (attendu : project root lors des runs)
- chemins absolus refusés
- `..` refusé
- cible résolue doit être sous le root
- caps : `max_bytes` / `max_items`

Opt-in (dangereux) :
- `allow_outside_root=true` (outil) + `root="..."` si besoin

### Intégration packs/CLI
- Ajout builtin alias registry : `fs -> blockbus-fs`

### Docs
- Nouveau guide : `docs/guide/21_pack_blockbus_fs.md`

### Tests
- Nouveau fichier : `tests/test_pack_blockbus_fs.py`
  - sandbox : traversal/absolute denied, caps max_bytes
  - intégration : `FSProvider` via ToolHub + `tools.batch` + `output.json`

## v28-D6 (pack officiel: blockbus-http — capability network)

Objectif: ajouter une capacité **network/HTTP** sans polluer le core, via un pack installable, avec un modèle de sécurité **SSRF-resistant** par défaut.

### Nouveau pack: `packs/blockbus-http/`

Packaging:
- `packs/blockbus-http/pyproject.toml`
- `packs/blockbus-http/src/blockbus_http/{__init__.py,manifest.py,tools.py}`
- `packs/blockbus-http/README.md`

Entrypoints:
- `blockbus.pack: http -> blockbus_http.manifest:get_manifest`
- `blockbus.tools: http -> blockbus_http.tools:register_tools`

Capabilités déclarées:
- `capabilities = ["network"]`

Aliases (pack manifest + builtin registry):
- `http`, `blockbus-http`

### Tools fournis (API stable)
- `http.request(method="GET", url, headers?, params?, json?, data?, timeout_sec=20, max_bytes=1_000_000, allow_redirects=false, verify_tls=true, retries<=3, backoff_sec=0.3, ...)`
- `http.get_json(url, headers?, params?, timeout_sec, max_bytes, verify_tls, ...)`
- `http.head(url, headers?, timeout_sec, allow_redirects, verify_tls, ...)`

Outputs: best-effort, JSON-serializable (`ok=false` + `error{code,message}`), avec cap de taille (`max_bytes`) et indicateur `truncated`.

### Modèle de sécurité (fail-closed)
Par défaut:
- schémas autorisés: `http`, `https`
- refus: `localhost`/loopback, IP privées, link-local (ex 169.254/16), et ranges non-global (multicast/réservé/unspecified)
- DNS non résolu => refus (fail-closed)
- redirects bloqués par défaut; si autorisés, le redirect cible est re-vérifié par la policy

Opt-in (dangereux) via `tool profile state` (fusionné par `tools.call`):
- `allow_localhost=true`
- `allow_private_ips=true`
- `allowed_hosts=["example.com", ...]` (allowlist stricte)

### Intégration packs/CLI
- Ajout builtin alias registry : `http -> blockbus-http`

### Docs
- Nouveau guide : `docs/guide/22_pack_blockbus_http.md`

### Tests
- Nouveau fichier : `tests/test_pack_blockbus_http.py`
  - policy offline (scheme/localhost/private ip denied)
  - serveur HTTP local éphémère (opt-in allow_localhost) + cap `max_bytes`
  - intégration ToolHub provider + `tools.batch` + `output.json`
## v28-D7 (BlockBux Studio — UI/UX power user)

Objectif: mettre en place une UI/UX « BlockBux Studio » (power user mais accessible) **sans nuire au core** :
- Wiring assistant : suggestions + preview + diff + apply (undoable)
- Outputs Studio : Text/JSON/Table/Messages/State + click-to-extract (insert transduce.extract)
- Project settings : profils + defaults (déjà présent)
- Packs manager : capabilities + provenance + commandes (enable/disable)
- Blocks library : macroblocks + load/save projet + expand inline (undoable)
- Timeline enrichie : liste filtrable navigable + jump to index + highlight

### UI — nouveautés
- **Outputs Studio** (Run):
  - onglets : Text / JSON / Table / Messages / State
  - JSON tree viewer + click-to-extract → insertion automatique de `transduce.extract` + `output.text/json` (undoable)
- **Timeline navigable**:
  - liste scrollable filtrable (texte + type), jump index, highlight node/edge
- **Wiring assistant**:
  - option `Diff details` : aperçu détaillé (nodes/edges/gates approx) par suggestion
- **Packs manager (Studio)**:
  - recherche, badges capabilities, provenance best-effort (counts ops/schemas via `origin.dist`)
  - boutons “Copy enable/disable” + “Copy JSON”
- **Blocks**:
  - persistance : `GET/POST /api/dev/blocks` (write gated)
  - `Expand inline` (undoable) : remplace `block.use` par sous-graphe

### Backend — ajouts UI-only (dev bridge)
- Endpoints confirmés/consommés par l’UI :
  - `GET /api/dev/packs`
  - `GET /api/dev/blocks`
  - `POST /api/dev/blocks` (gated `X-BlockBus-Dev-Write: 1` + allow_write_artifacts)
- CORS: allow headers `x-blockbus-dev-run,x-blockbus-dev-write`

### Build/Packaging UI
- Rebuild Vite (`ui/dist`) et recopie vers `src/blockbus/ui/static/` pour servir l’UI sans Node.

### Docs
- Nouveau manuel complet : `docs/ui/blockbux_studio.md`
  - manuel Normal/Expert/API + endpoints + mécanismes + extension guide

### Tests
- UI: build TypeScript + Vite (smoke).
- Core: aucun changement requis.


## v28-D8 (Core hardening: parallel/fanin lowering + packs fail-closed + ingress.merge_json)

### Core — flow.parallel / flow.fanin abaissés (plus de runtime composite flow.*)
- `flow.parallel` est **loweré** en nodes structurels :
  - `kernel.parallel_init`
  - `kernel.parallel_branch_enter`
  - `kernel.parallel_branch_exit`
  - `kernel.parallel_commit`
- `flow.fanin` est **loweré** en `kernel.fanin`.
- Invariant: **aucun** node `flow.parallel` / `flow.fanin` ne doit atteindre `runtime_execute._exec_flow`.
  - Si cela arrive: RuntimeError explicite (“compiler/regime-2 lowerer bug”).

Semantique:
- branches exécutées **séquentiellement** (déterminisme), avec snapshots d’env isolés.
- `mode: threads` est accepté mais ignoré (event `kernel.parallel.warning`).

### Regime 2 — safety pass
- `runtime/run.py` applique `lower_flow_nodes_in_graph(graph)` avant exécution (après expand macroblocks),
  pour couvrir graphs code-first / import UI legacy.

### Fan-in ops
- Ajout builtin: `ingress.merge_json` (symétrique de `ingress.merge_text`)
  - produit `data.json/v1`
  - écrit `output.json` (par défaut)
  - stocke `vars.ingress_merge.*`

### Packs — hardening fail-closed (remote registry + pip URL/VCS)
- Ajout `packs/policy_config.py` (lecture `blockbus.toml`)
- Remote registry sources:
  - fetch URL **désactivé par défaut**
  - allowlist host optionnelle (`allow_remote_registry_hosts`)
  - http clair désactivé par défaut (`allow_remote_registry_http=false`)
- `packs install`:
  - specs pip URL / VCS **refusés par défaut**
  - activation explicite via:
    - `[plugins].allow_pip_url=true`
    - `[plugins].allow_pip_vcs=true`

### CLI
- Ajout `src/blockbus/__main__.py` → `python -m blockbus --help` fonctionne.

### Docs
- Mise à jour :
  - `docs/guide/02_circuit_dsl.md`
  - `docs/guide/07_parallel_examples.md`
  - `docs/guide/13_packs_plugins_security.md`
  - `docs/ui/blockbux_studio.md` (note sur nodes kernel.*)

### Tests
- Ajout :
  - `tests/test_parallel_lowering_compile.py` (compile élimine flow.parallel/fanin)
  - `tests/test_ingress_join_merge_json.py` (fan-in JSON via ingress.join + merge_json)
  - `tests/test_packs_policy_failclosed.py` (remote registry + pip VCS fail-closed)



## v28-D9 (UI: Fold structural kernel nodes — Normal vs Expert)

### Objectif
- Garder le core strict (lowering `flow.parallel/fanin` en `kernel.*`) **sans dégrader la lisibilité** dans BlockBux Studio.
- Implémenter un “fold” **purement UI** en mode **Simple**, avec un accès complet en mode **Expert**.

### UI — Folding (view-only)
- Mode **Simple** (`nodeMode=simple`) :
  - l’UI “plie” les noeuds structurels suivants :
    - `kernel.parallel_*` → affiché comme `fold.parallel` (fan-out/fan-in visibles par branches)
    - `kernel.fanin` → affiché comme `fold.fanin`
  - les noeuds `fold.*` sont **non-connectables** et **non-draggables** (view-only).
  - tentative de connexion vers `fold.*` : bloquée + message “passe en Expert”.
- Mode **Expert** (`nodeMode=expert`) :
  - aucun folding : les vrais `kernel.*` restent visibles/inspectables.

### Invariants respectés
- Aucun changement :
  - wire format des Messages
  - IR export/import
  - runtime/kernel
  - endpoints UI
- Le folding est un **view layer** : le run utilise toujours le graphe “réel” (state/export).

### Implémentation
- `ui/src/App.tsx`
  - construit un graphe de vue en Simple : masque certains `kernel.*` et injecte des nodes `fold.*` + edges de liaison.
  - map run highlight (node actif/touché) vers `fold.*` quand nécessaire.
  - guard UI : connections vers `fold.*` refusées.
- `docs/ui/blockbux_studio.md` : ajout de la section “Folding des noeuds structurels”.
- `ui/package.json` : build script rendu robuste (pas de dépendance à un `.bin/tsc` cassé dans les zips).

### Tests
- Core: `python -m pytest -q` → OK (inchangé).
- UI: `npm run build` → OK (tsc + vite).
