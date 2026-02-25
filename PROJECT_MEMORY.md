# BlockBus — Mémoire projet (source de vérité)

## Objectif
BlockBus est une **bibliothèque / métalangage Python** pour orchestrer des *circuits* composés de LLM et de non‑LLM (tools externes, scripts, mémoire, humains‑in‑the‑loop, etc.).

Deux régimes d’usage :
- **Régime 1 (low/no‑code)** : circuits en **YAML/JSON** + CLI (exécution, export, catalog UI).
- **Régime 2 (code‑first)** : API Python (Builder/Graph) pour “dessiner en code” un circuit, intégrable dans d’autres projets.

Invariants :
- BlockBus **ne “possède” pas** les tools/LLMs : il fournit des interfaces/adapters/plugins.
- **Gates = contrats/politiques** (fail‑closed par défaut) ; `when` = condition d’activation.
- **Message M** est l’unique objet sémantique (enveloppe + payload), portable et “graftable”.

## Fonctionnement (résumé)
- **Message M** (core + extensions) transporte : meta/refs/privacy/epistemic + payload `text|structured|...`.
- **Structured schemas** : core strict (ex: `llm.output/v1`, `tool.result/v1`), et schemas d’extension acceptés (round‑trip via `StructuredUnknown`).
- **IR Graph** : nodes (op + params) + edges (src/dst + ports + gate + when).
- **Kernel** : exécute un circuit (actuellement stratégie “première edge qui passe”, fan‑out prévu).
- **runtime_execute** : sémantique d’exécution des ops (built-ins + plugins via registry) + traçage d’events.

### Contrats / Ports / Bundles
- **Ports** (OpSpec) décrivent ce qu’un op accepte/émet (kinds + schemas).
- **MessageBundle** (best‑effort) dans `state["_bb"]` :
  - `last_message` (primary)
  - `last_messages` (liste)
  - `last_by_port` (ex: `out`, `out.result`, `out.<name>`)
  - `primary_port`
- Les **gates** peuvent sélectionner/valider un message par port (`gate.input = "out.result"`, etc.).

## Tools (vision stable)
- `tools.call` reste **le block unique** pour appeler un tool.
- Les tools sont décrits par une **ToolSpec** (Message M structured `tool.spec/v1`) :
  - `classes` (tags/catégories), `inputs_schema`, `outputs[]`, `state.defaults`, etc.
- **ToolProfiles** (config projet) : nom stable → tool + state (defaults), modifiable via config/CLI/UI.

## État du projet (baseline v20)
- UI no‑code (ReactFlow) : undo/redo, reset/clean, import/export complet, palette, tooltips.
- Ports dynamiques en UI : handles multi‑ports + `src_port/dst_port` dans le wiregraph.
- `tools.call` :
  - support `profile` (ToolProfiles)
  - publie `out.result` (wrapper `tool.result/v1`) + `out`/`out.<name>` (outputs typés si possible)
- ToolSpec “hybrid best‑effort” : peut inférer un JSON Schema depuis type hints.
- Catalog UI export inclut `tools:[{name, provider, spec}]`.

Limites connues :
- Fan‑out **possible** via `edge_strategy="all"`, mais l’état reste **partagé** entre branches (pas d’isolation de branche).
- L’UI câblait surtout via contrats ; le *wiring* (mappings `in/out`) restait majoritairement manuel.

## État v21‑A (UI + ergonomie, sans kernel)
Objectif v21‑A : rendre l’UI **assistante** sans changer le runtime kernel.
- **Auto‑wire (best‑effort)** lors de la création d’edges : préremplissage de `out`, `from_env`, `user_prompt`, etc.
- **Transducers (adapters)** : ops `transduce.*` + suggestion/ insertion 1‑hop si ports incompatibles.
- **ToolProfiles** : diff + confirmation plus stricte avant application.

## Prochaine marche (v21‑B / kernel)
- ✅ v21‑B1 : `edge_strategy="all"` + scheduler FIFO déterministe.
- v21‑B2 : IngressGate minimal (fan‑in) pour composer/merger des bundles.


## État (v22)

- UI : insertion de **chaînes** de transducers (jusqu’à 2 hops) quand aucun contrat direct n’est trouvé.
- Runtime : ajout du transducer `transduce.parse_json` (data.text/v1 → data.json/v1).
- Runtime : `tools.call` expose désormais les sorties typées (ToolSpec.outputs) aussi comme **clés top-level** dans le return dict (pour faciliter l’auto-wiring state-based).
- Tests : ajout d’une couverture dédiée transducers/tools.call typed outputs.

## État (v23)

- UI : **dialog “Suggest edges”** (A1) : propose des edges compatibles (directs ou via transducers), avec scope (selected source/target/all) et application en 1 clic.
- UI : **auto-wire élargi** (A2) : support `prompt.compose`, `prompt.edit`, `prompt.save`, `memory.*_search.query`, `transduce.*.input` (channel selection) en plus des règles existantes.
- UI : `onConnect` peut désormais proposer une **chaîne de transducers (<=2)**, pas seulement 1-hop.
- Doc : ajout `docs/spec/ui_suggest_edges_v1.md`.

### v23-A3 + v23-A4 (minimaliste, complet)

- UI : “Suggest edges” ajoute des **filtres** (direct only / max chain / category dst), la **sélection multiple** et une explication (Reason) par suggestion.
- CLI : `blockbus graph doctor` sait **suggérer** des liens compatibles (`--suggest-links`) et appliquer un **autofix safe** (`--autofix-links`) en insérant edges/transducers (sans autowire de params).


### v23-A.5 (UI)

- UI : “Suggest edges” ajoute **2 modes** :
  - *Normal* : applique les suggestions **sans gates** (aucune configuration automatique).
  - *Expert* : peut ajouter `port_contract` (selon `ui_prefs.dev.autoPortContract`).
- UI : ajout d’un **dry-run preview** (résumé des nodes/edges/gates ajoutés) + un **apply limit** (sécurité).
- Application batch : **atomique** (1 entrée d’historique) → Undo/Redo rollback complet.
