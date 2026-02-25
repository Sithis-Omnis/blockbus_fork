# 12 — Guidelines : ajouter des ops / tools / schémas / UI (sans casser la philosophie)

Ce guide est volontairement **pragmatique** : où mettre le code, quels fichiers toucher, quels invariants respecter, et quels tests ajouter.

## 0) Avant de coder : *où* doit vivre l’extension ?

BlockBus a **deux voies** :

- **Voie canonique (métalangage)** : `IR (CognitiveGraph) → Kernel → exec_ir_node → ops/tools/gates`.
  - C’est ce que l’UI no‑code orchestre.
  - C’est là que doivent vivre les nouveaux *blocks atomiques* (ops), contracts (ports/gates), tools “callables”, etc.

- **Voie cognitive optionnelle (PVM‑lite)** : `Scene → Acts → Verify → Execute → Render`.
  - Très utile pour des patterns “agentiques”, mais **non canonique** pour le no‑code.
  - À traiter comme *pack/plugin* ou “bibliothèque au‑dessus”, pas comme la voie principale.

**Règle simple**
- Si tu veux que ça soit **graphable et auditable** par l’UI : fais une **op** (ou une suite d’ops) côté Kernel/IR.
- Si tu veux un pipeline “agentique” conversationnel : implémente-le côté PVM‑lite **en pack** (ou module isolé), avec tests smoke.

---

## 1) Ajouter une OP (operator) — le chemin standard

### 1.1 Choisir le nom
- Format recommandé : `namespace.verb` (ex: `input.user_text`, `llm.chat`, `memory.search`, `debug.tap`).
- Évite les noms ambigus type `chat.loop` si ce n’est pas une boucle.
- Une op = **une étape atomique** (pas de node composite “magique”).

### 1.2 Implémenter l’op
Deux options :

**A) Op builtin (dans le core)**
- Implémentation : `src/blockbus/circuit/runtime_execute.py` (registre `BUILTIN_OPS`).
- Spécification : `src/blockbus/ops/builtins.py` (OpSpec + ports + JSON schema I/O).
- UI meta (palette) : `src/blockbus/ui/builtin.py`.

**B) Op plugin (pack installable)**
- Code dans un package séparé (ex: `bb_ext/ops.py`).
- Enregistrement via entrypoint `blockbus.ops`.
- La spec (`OpSpec`) doit être fournie (ou inférée via annotations, mais c’est moins robuste).

### 1.3 Toujours fournir une spec utilisable
Pourquoi :
- l’UI “mode simple” a besoin de champs,
- `port_contract` a besoin de ports,
- `graph validate` / `doctor` / `link_suggest` deviennent efficaces.

Checklist OpSpec :
- `inputs_schema` (JSON schema) : expose les champs essentiels
- `outputs_schema` : au minimum `{"type":"object"}` si tu ne sais pas
- `in_ports` / `out_ports` : déclare kinds/schemas si l’op trace des Messages structurés

### 1.4 Tracer un Message M quand c’est pertinent
Les gates (ex `port_contract`, `require_primary`, `ingress.join`) s’appuient sur `_bb.last_message`.

Donc :
- une op “source” devrait produire un Message primaire (`data.text/v1`, `llm.output/v1`, `tool.result/v1`, etc.).
- une op “tap/sink” ne doit pas casser le message (pass‑through : snapshot + restore si besoin).

### 1.5 UI : champs essentiels + reset overrides
Si l’op est user‑facing :
- ajoute des champs “simple” via `inputs_schema`
- ajoute `reset_keys` (UI‑only) dans `BlockUIMeta` si tu veux un bouton “Reset vers env/profil”.

---

## 2) Ajouter un TOOL (outil appelable) — l’op `tools.call` fait le pont

### 2.1 Principe
- Le kernel ne connaît pas les tools.
- `tools.call` encapsule : `tool.call/v1` → exécution → `tool.result/v1`.

### 2.2 Implémenter un tool local
- Fichier : `src/blockbus/tools.py` (ou un module plugin)
- Enregistrement : décorateur `@tool(...)` ou entrypoint `blockbus.tools`.

Toujours fournir :
- un nom stable (`namespace.tool_name`)
- une signature claire (inputs dict)
- une spec (inputs/outputs) best‑effort

### 2.3 Sécurité (important)
Si ton tool touche au réseau, filesystem, subprocess :
- documente les capacités
- respecte la philosophie “fail‑closed”
- passe par allowlist/plugins quand c’est du code externe

---

## 3) Ajouter un schéma structuré (schemas)

### 3.1 Pourquoi
Les Messages structurés core (`tool.call/v1`, `llm.output/v1`…) sont stricts.

Mais BlockBus doit aussi accepter des schémas inconnus (ex: `data.text/v1`) via `StructuredUnknown`.

### 3.2 Ajouter un schéma dans le core
- Fichiers : `src/blockbus/schemas/core.py` (ou `schemas/cog.py` pour optional)
- Enregistrer dans le `SchemaRegistry`.

### 3.3 Ajouter un schéma via plugin
- entrypoint `blockbus.schemas` : expose soit une classe Pydantic, soit un hook `register(registry)`.

Règles :
- versionne tes URIs (…`/v1`)
- `extra="forbid"` si tu veux du strict
- pense aux migrations (upgrade) si tu changes un schéma

---

## 4) Ajouter des métadonnées UI (palette / forms)

L’UI consomme un catalog JSON (voir `blockbus catalog …` ou `ui_catalog.default.json`).

### 4.1 Pour un builtin
- `src/blockbus/ui/builtin.py` : ajoute `label`, `category`, `help`, `color`, `reset_keys`.

### 4.2 Pour un plugin
- entrypoint `blockbus.ui` (UIRegistry)
- garde le UI meta minimal et stable

---

## 5) Tests & “Definition of Done” (DoD)

Pour chaque nouvelle op/tool *user‑facing* :

- ✅ `python -m compileall -q src`
- ✅ `pytest -q`
- ✅ si UI touchée : `cd ui && npm ci && npm run build`
- ✅ UI embarquée : copier `ui/dist → src/blockbus/ui/static/`
- ✅ pas de `ui/node_modules` dans le zip

Ajoute **au moins** :
- un test unitaire pour la nouvelle op/tool
- un test d’intégration “petit graph” si c’est un bloc critique

---

## 6) Où ranger les nouveautés (rappel rapide)

- Kernel/IR : `src/blockbus/core`, `src/blockbus/ir`, `src/blockbus/circuit`, `src/blockbus/ops`, `src/blockbus/gates.py`
- Ops builtin : `circuit/runtime_execute.py` + `ops/builtins.py` + `ui/builtin.py`
- Tools : `tools.py` (+ plugins)
- UI meta & dev API : `src/blockbus/ui/*` (dev only)
- PVM‑lite : `src/blockbus/runtime/*`, `chains/*`, `connectors/*` (idéalement packifié)

---

## 7) Extension PVM‑lite (si tu en ajoutes)

PVM‑lite est une force, mais il faut éviter l’ambiguïté “c’est la voie canonique”.

Guidelines :
- garde PVM‑lite **trace‑first** (le renderer doit dériver de la trace)
- ajoute des **tests smoke** (runner + chain)
- évite les collisions de noms (ex: deux “repair” différents)
- si ça grandit : packifie (`blockbus[pvm]` ou pack installable)


---

## 8) Ajouter un module (core) — *boring, testable, greffable*

Beaucoup d’évolutions souhaitées ne sont pas des ops (ex: `ir.validate`, `packs.identity`, `ui.hints`).

### Règles
- Module = **fonction pure** quand possible (input → output), sans side effects.
- Expose une API minimale et stable.
- Ne pas mélanger “UI-only” et “runtime” dans le même module.

### Exemple : IR validator
- Code : `src/blockbus/ir/validate.py`
- CLI : `blockbus graph validate ...`
- Tests : graph minimal (dangling edge, op inconnue, fan-in doctrine)

### Exemple : UI hints
- Code : `src/blockbus/ui/hints.py`
- Exposition : `/api/dev/catalog`
- Tests : unit (payload shape) + (optionnel) test d’intégration HTTP

---

## 9) Ajouter un tool provider / plugin pack

### Tool provider (entrypoints)
- Groupe : `blockbus.tools`
- Expose : une fonction `register(hub)` ou des fonctions décorées `@tool`
- Déclare les capacités (network/filesystem/subprocess) dans le `PackManifest`

### Pack manifest (entrypoints)
- Groupe : "blockbus.pack" (entrypoint group)
- Retourne : dict compatible `PackManifest`

### Sécurité
- Le pack ne sera chargé que si :
  - il est **installé**, et
  - il est **allowlisté** (`plugins.allow`)
- Si le pack utilise des capacités risquées : documenter et exiger un consentement explicite (et idéalement une policy runtime).

---

## 10) UI frontend (React) : pas de magie

- Les templates doivent générer un **graph d’ops** (pas un node composite).
- Les “defaults” viennent du serveur (`project_defaults`) et ne sont pas *obligatoirement* écrits dans les params.
- En normal vs expert :
  - normal = pas de gates visibles
  - expert = gates visibles + JSON brut

