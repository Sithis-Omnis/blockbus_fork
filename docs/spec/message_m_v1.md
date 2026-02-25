# Message M v1 (BlockBus)

Ce document fixe la **spécification pratique** de `blockbus.message.Message` pour le core BlockBus.

Objectif : une **grammaire commune** (LLM / tools / humains / scripts) qui reste **greffable**.

> Important : Message M est **central** (lingua franca), mais **pas obligatoire** partout.
> Le kernel/IR reste générique : un projet peut n’utiliser que l’IR + gates, ou que Message M,
> ou le tout.

---

## 1) Deux couches : core vs extensions

### 1.1 Core (stable, policy-relevant)
Le **core** est ce sur quoi les gates/ports/contrats peuvent compter (et ce qui est utile
pour expliquer une décision de routage en UI).

- `meta`
- `payload`
- `epistemic` (policy-relevant)
- `privacy` (policy-relevant)

API :
- `Message.core_dict()`
- `Message.core_json()`

### 1.2 Extensions (optionnelles)
Le reste est **optionnel** et peut évoluer plus vite :

- `refs`
- `modulation`
- `trace`

API :
- `Message.ext_dict()`
- `Message.ext_json()`

### 1.3 Envelope wire (recommandé pour interchange / UI)
Pour transporter Message M en deux couches explicites :

- `Message.to_wire()` → `{core, ext?}`
- `Message.from_wire(...)` → accepte `{core, ext}` **ou** un dict plat

Cela permet une UI (ou un log) qui dépend seulement du core, tout en conservant
les extensions.

---

## 2) Alias JSON : `schema`

Les payloads structurés utilisent un champ JSON **canonique** :

- `schema` (URI)

Dans le code Python, la propriété interne est :

- `schema_uri`

La sérialisation stable du core active les alias (`by_alias=True`) :

- en JSON on voit `schema`
- en Python on manipule `schema_uri`

---

## 3) Payloads structurés : strict core + extension-friendly

Le core définit des schémas structurés “canoniques” (URIs), ex :

- `llm.prompt_request/v1`
- `llm.output/v1`
- `tool.call/v1`
- `tool.result/v1`
- `memory.op/v1`
- `policy.decision/v1`

### 3.1 Strict sur les schémas core
Les schémas core sont **validés strictement** (`extra=forbid`).

### 3.2 Schémas inconnus (extensions)
BlockBus doit rester greffable : un projet peut injecter ses propres URIs.

- Si un URI n’est pas connu du core : on le préserve via `StructuredUnknown`.
- Les champs additionnels sont conservés (`extra=allow`).

API :
- `make_structured(schema_uri, data)` → **strict**, raise si inconnu
- `make_structured_any(schema_uri, data)` → **extension-friendly**


### 3.3 Payload.structured est extensible (plugins)

`payload.structured` accepte **n’importe quelle sous-classe de `StructuredBase`**.

- Les schémas core sont fournis par le core.
- Des **schema packs** peuvent enregistrer des schémas additionnels (plugins) sans modifier BlockBus.

Quand un message arrive en *wire dict* (`schema` + champs), le core parse :
- schéma connu → modèle strict
- schéma inconnu → `StructuredUnknown` (round-trip)

### 3.4 Champ libre : `payload.raw`

Un message *typé* peut aussi transporter un champ libre :

- `payload.raw` peut contenir **n’importe quoi** (JSON-like ou objet Python).

Cela sert à transporter des données non standard sans les promouvoir en schéma.


---

## 4) Patterns recommandés

### 4.1 Workflow LLM avec boucle
Un “agent” est un **pattern de circuit** :

- normalisation entrée → mémoire → LLM → décision → tool → boucle

La boucle est exprimée via :

- edges avec `when` + `gate`
- ou les structural ops `flow.*` / `kernel.*` en DSL

### 4.2 Rôles d’agents
Les rôles sont des conventions de niveau circuit (pas un concept imposé au kernel) :

- `meta.sender.kind = "agent"`
- `meta.sender.id = "reviewer" | "writer" | ...`
- prompts paramétrés par `prompt_ref` / `vars.prompts.*`

---

## 5) Stabilité

Stable (v1) :
- `Message.core_dict()` / `core_json()`
- `Message.to_wire()` / `from_wire()`
- champ `schema` en JSON
- core schemas existants
- fallback `StructuredUnknown`

Évolutif :
- contenu exact des schémas non-core
- champs d’extension (refs, modulation, trace)
