# Ports & Gates v1

Ce document fixe la sémantique minimale des **ports** et **gates**.

But : permettre la **compatibilité** (types de messages) et la **permission** (politiques) sans
agentifier le kernel.

---

## 1) Ports (message-level)

Les ports vivent à deux niveaux :

1) **IR edge metadata** : `src_port`, `dst_port` sur `IREdge`.
2) **Opspec contracts** : déclaration optionnelle des ports d’un opérateur (`OpSpec.in_ports/out_ports`).

Un port (v1) exprime :
- `kinds` : valeurs acceptées de `Message.payload.kind` (ex. `text`, `structured`)
- `schemas` : URIs acceptées si `kind == structured` (ex. `tool.result/v1`)

Empty lists ⇒ “accepte tout”.

---

## 2) Gates (edge contracts)

Les gates sont évaluées après `when`.

- `when` : *éligibilité temporelle* (condition)
- `gate` : *contrat/politique* (compat/permission/validation)

Par défaut : **fail-closed**.

### 2.1 Overrides explicites
Chaque gate dict peut spécifier :

- `on_missing: "allow"|"block"` (défaut `block`)
- `on_error: "allow"|"block"` (défaut `block`)

---

## 3) Types de gate (v1)

### A) Paths
Vérifie que certains chemins existent dans `state`.

```yaml
- gate:
    type: paths
    require: ["vars.user_id", "assets.prompts.default"]
```

### B) Expr
Évalue une expression via l’évaluateur fourni au kernel (`eval_edge`).

```yaml
- gate:
    type: expr
    expr: "vars.risk < 0.2"
```

### C) Message/schema
Valide le **dernier message** produit (`state._bb.last_message` (recommandé) ou fallback `state._bb.last.result`) :

```yaml
- gate:
    type: message/schema
    schemas: ["llm.output/v1", "tool.result/v1"]
```

Optionnel :
- `kinds: ["structured"]`
- `epistemic_modes: ["observation", "plan", ...]`
- `privacy_scopes: ["private", "project", ...]`

### D) Port contract
Deux modes :

#### D1) Contrat explicite dans la gate

```yaml
- gate:
    type: port_contract
    dst_accepts:
      kinds: ["structured"]
      schemas: ["llm.output/v1"]
```

#### D2) Contrat via Opspec
Si `ctx.ops` expose `get_meta(op)` et que `OpSpec.in_ports` est renseigné,
le gate peut vérifier que le message est acceptable par le port `dst_port`.

```yaml
- gate:
    type: port_contract
    # utilise dst_port de l'edge + OpSpec.in_ports
```

> Note : v1 reste minimal. Si l’opérateur n’a pas de ports déclarés,
> le gate peut bloquer (fail-closed) ou être configuré avec `on_missing: allow`.

### E) Gates adaptatives (repair)

Par défaut, une gate **bloque** si le message ne matche pas le contrat.
Cependant, `port_contract` supporte un mode **adaptatif** : tenter de réparer
le message avant de décider.

Activation :

```yaml
- gate:
    type: port_contract
    mode: adapt
    # ou repair: true
```

Réglages (v1) :

- `repair_mode: deterministic|pydantic|llm` (défaut `deterministic`)
- `repair: { mode: llm, llm: true }` (équivalent)

Sémantique v1 :
- deterministic : tente `text -> structured` via parse JSON
- pydantic : si un SchemaRegistry connaît le schéma attendu, valide strictement (sinon échec)
- llm : si `ctx.llm` existe ET si explicitement activé, demande au LLM de produire un JSON object

Note : pour bénéficier de la validation pydantic sur des schémas non-core, installe un **schema pack** (plugin) qui enregistre ces schémas dans `Project.schemas`.

Les réparations sont **tracées** :
- ajout d’un `kernel.message` (wire envelope) dans `state.trace`
- `state._bb.last_message` mis à jour
- events `gate.repair` / `gate.repair.llm.*` si un `event_sink` est actif

---

## 4) Events

Le kernel émet des events dicts. Forme minimale :

- `type`
- `ts`
- `run_id` (si `RunContext.run_id` disponible)
- `step` (si disponible)

Les events d’arêtes incluent `gate_result` (reason + details).

---

## 5) Stabilité

Stable (v1) :
- types de gate ci-dessus
- overrides `on_missing/on_error`
- port fields `kinds/schemas`

Évolutif :
- enrichissement du resolver opspec (builtins, auto-inference)
- policies plus riches (deny-lists, rate-limits persistants, etc.)
