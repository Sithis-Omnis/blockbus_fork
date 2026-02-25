# Blockbus — Spécification Kernel + IR (MVP)

Ce document fixe la **spécification minimale et stable** du cœur d’exécution Blockbus.
Il est conçu pour supporter deux régimes :

## Régime 1 (no‑code / quasi no‑code)
- Circuit DSL en YAML/JSON
- CLI (instanciation de projet, paramètres, exécution)

## Régime 2 (librairie Python)
- Composition programmatique des pipelines
- Exécution directe *sans* passer par le runner DSL

Principe directeur : **les frontends compilent vers un graphe IR**, et **un kernel unique exécute ce graphe**.

Nuance importante : le kernel est la **référence** la plus pratique, mais il n’est pas “obligatoire”.
En régime 2, un projet peut n’adopter que :
- Message M (grammaire commune),
- ou l’IR + gates (projection graphe + contrats),
- ou l’ensemble (IR + kernel + runner).

---

## 1) Concepts centraux

### 1.1 Message (F / M)

Le format canonique d’enveloppe est `blockbus.message.Message`.

**Garantie MVP** : le kernel n’impose pas un payload spécifique, mais les gates/nodes avancés
doivent préférer `Message` pour : traçabilité, statut épistémique, et privacy.

Recommandé :
- `payload.kind = "text"` (entrée utilisateur, sorties outils)
- `payload.kind = "structured"` avec `schema` (URI) (ex : `tool.call/v1`, `llm.output/v1`)

### 1.2 IR Graph (vendor‑neutral)

L’IR “neutre” est dans `blockbus.ir.graph` :

- `IRNode(node_id, op, params)` *(alias legacy : `opcode`)*
- `IREdge(src, dst, when=None, gate=None, src_port=None, dst_port=None)` *(alias legacy : `condition`)*
- `CognitiveGraph(nodes, edges, entry)`

**Règle MVP (régime 1)** : chaque step YAML devient un nœud IR, relié séquentiellement.

Extensions prévues (pas encore stabilisées) :
- entrées multiples (`entries: list[str]`)
- ports/contracts par node
- politiques d’arêtes (`strict|repair|route|drop`)

### 1.3 Contrat d’exécution d’un nœud

Le kernel ne “possède” ni LLM, ni tools, ni mémoire.
Il délègue l’exécution à un callback :

```python
from typing import Any
from blockbus.ir.graph import IRNode


def execute_node(node: IRNode, state: dict, ctx: Any) -> Any:
    """Host-provided node executor.

    The kernel is deliberately dumb: it calls this function to execute each IRNode.
    """
    ...  # pseudo
```

Où :
- `state` est l’état mutable (compat régime 1)
- `ctx` est typiquement un `Project` (LLM, mémoire, tools registry, config)

Une interface `Node` sync/async et des Ports first-class sont prévus ensuite.

---

## 2) RuntimeKernel (cœur d’exécution unique)

Implémenté dans `blockbus.core.kernel.RuntimeKernel`.

### 2.1 Responsabilités

Le kernel :
- parcourt le graphe IR depuis un nœud d’entrée
- évalue les conditions d’arêtes (si présentes)
- appelle `execute_node(...)` pour chaque nœud visité

Le kernel ne :
- charge pas de providers LLM
- n’exécute pas d’outils en direct (hors callback)
- ne parse pas le YAML

### 2.2 Conditions d’arêtes

Une arête (`IREdge`) peut porter `condition: str`.

Le kernel accepte des prédicats optionnels :

```python
from typing import Any, Callable, Dict, Optional
from blockbus.core.kernel import RuntimeKernel


EvalExpr = Callable[[str, Dict[str, Any]], Any]


kernel = RuntimeKernel(
    eval_when=None,  # Optional[EvalExpr]
    eval_edge=None,  # Optional[EvalExpr]
)
```

Sans prédicat, les arêtes avec `when`/`gate` non‑vides sont considérées comme non‑match (fail‑closed).

### 2.3 Gates (contrats)

Une arête (`IREdge`) peut porter `gate` en plus de `when`.

Intuition :
- `when` = *quand* activer la transition (timing)
- `gate` = *a‑t‑on le droit / est‑ce compatible ?* (contrat/politique)

Le kernel ne fournit qu’un noyau minimal, mais supporte un registre externe (host‑provided) via `state['_bb']['gates']`.

Gates builtin (MVP) :
- `gate: "pass"` ou `None` → autorise
- `gate: {"require": ["vars.user_id", "assets.prompts.default"]}` → autorise si tous les chemins existent
- `gate: {"expr": "vars.risk < 0.2"}` → autorise si l’expression évalue vrai

Gates v1 (recommandé) :
- `type: message/schema` : valide le dernier `Message` produit (schema/kind)
- `type: port_contract` : contrat message-level (kinds/schemas), explicite ou via opspec
- overrides explicites : `on_missing`, `on_error`

---

## 3) Régime 1 : Circuit DSL (YAML/JSON)

### 3.1 Compilation

`blockbus.circuit.compile.compile_circuit(spec)` produit un `CognitiveGraph`.

### 3.2 Exécution

`blockbus.circuit.runner.run_circuit(...)` :
- charge les plugins d’opérateurs (`uses:`)
- initialise `state` *(alias legacy: `env`)*
- compile `CircuitSpec` → `CognitiveGraph`
- exécute via `RuntimeKernel`
- optionnel : `event_sink=` pour recevoir les events (`kernel.*` + `kernel.message`)

Les opcodes de contrôle de flux (`flow.if`, `flow.for`, `flow.while`, `flow.parallel`) sont conservés
comme nœuds IR au MVP : c’est l’exécuteur de nœud qui les interprète.

---

## 4) Tools vs Nodes

### 4.1 Tools (capacités externes)

Blockbus fournit un registre minimal : `blockbus.tools.ToolRegistry`.
Un tool est un callable Python, enregistré sous un nom.

### 4.2 Node générique d’appel tool

En régime 1, l’opérateur builtin `tools.call` est le pont générique.
En régime 2, tu peux wrap un tool dans un Node, ou l’appeler directement.

---

## 5) Stabilité (MVP)

Stable :
- `CognitiveGraph`, `IRNode`, `IREdge` (champs minimaux)
- `RuntimeKernel.run(...)` *(param préféré: `state=` ; `env=` reste supporté)*
- `ToolRegistry.register/call`

Non‑stable (susceptible d’évoluer vite) :
- pipelines d’agents avancés (PVM‑lite, patterns AMC)
- constructs loops/parallel first‑class kernel
- sugar CLI/UX
