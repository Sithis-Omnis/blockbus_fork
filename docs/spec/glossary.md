# Glossaire (termes normatifs)

Ce glossaire fixe les définitions **normatives** utilisées par BlockBus.

L’objectif : éviter les synonymes ambigus ("block" vs "op" vs "tool"…), et garder l’UI optionnelle.

---

## Block

Un **block** est une brique que l’UI no‑code affiche et connecte. Un block correspond **en général** à un **op** (operator), mais il peut aussi être :
- un *macro-block* (un sous‑graphe),
- un *block virtuel* (UI seulement, qui compile vers plusieurs ops).

Le runtime n’a pas besoin de connaître le concept de block : il exécute des **ops**.

## Op (operator)

Un **op** est un nœud exécutable par le kernel. Dans un graphe IR, un nœud est :
- `IRNode(node_id, op, params)`

Contrat d’exécution (MVP) :
- signature : `(params, state, ctx) -> dict | Message | Any`
- les ops built‑in (ex: `llm.chat`, `tools.call`, `memory.search`) sont implémentées par le runtime.
- les ops custom viennent de plugins (`blockbus.ops`) ou de modules locaux.

## OpSpec

Une **OpSpec** décrit un op pour :
- l’UI (formulaire params),
- les gates `port_contract` (contrats de ports),
- la validation statique (doctor).

Champs importants :
- `inputs_schema` (JSON schema des params)
- `in_ports` / `out_ports` (contrats)

## Tool (outil externe)

Un **tool** est une capacité externe appelée via `tools.call`. Un tool n’est pas un op.

BlockBus n’embarque pas les tools : il fournit une interface de **providers** (`blockbus.tools`) pour lister/appeler des tools.

## Adapter

Un **adapter** est un adaptateur d’intégration (LLM, compat OpenAI, Ollama natif, LMStudio…).

Exemple : `OpenAIAdapter`, `OllamaAdapter`.

## Connector

Un **connector** est une brique de transformation/politique autour du flux :
- validation pré-vol,
- réparation de messages,
- critic/reviewer,
- store (mémoire),
- etc.

Les connectors existent pour composer des passes (router/reflexive/strict/writer) sans “tout mettre dans un op”.

## Gate

Une **gate** est un contrat attaché à une arête (`IREdge.gate`).

- `when` : condition d’activation (“quand”) ;
- `gate` : contrat/permission/compatibilité (“a‑t‑on le droit ?”).

Une gate peut être **adaptative** : si le message ne matche pas, elle peut appeler le Repair Engine.

## Repair Engine

Le **Repair Engine** tente de transformer un message pour le rendre conforme (déterministe, pydantic, et optionnellement LLM).

Il ne doit jamais “inventer silencieusement” : toute réparation doit être traçable (events + trace).

## RunState

Le **RunState** est l’état mutable passé au kernel et aux ops. Par convention :
- `state["trace"]` : liste d’événements/messages (best-effort)
- `state["_bb"]` : namespace interne (ex: `last_message`, `event_sink`, `current_node_id`)

`env` est un alias legacy : le terme canonique est **state**.

## RunContext (ctx)

Le **RunContext** (`ctx`) est un objet host‑provided, typiquement un `Project`.

Il expose :
- config (TOML)
- registre ops
- adapters LLM
- mémoire
- tool hub
- registry schemas
- (optionnel) UI registry
