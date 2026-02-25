# Ops & plugins (blocks installables)

Dans BlockBus, un **op** (operator) est la forme canonique d’un **block** exécutable.

- Un *block* = une brique que l’UI peut afficher et connecter.
- Un *op* = l’implémentation runtime (fonction Python) exécutée par le kernel.

> L’UI est **optionnelle** : l’absence de metadata UI ne doit jamais casser l’exécution.

Ce document donne ce qui est **implantable aujourd’hui**. Pour le guide complet (ops/schemas/tools/ui), voir :
`docs/plugins/guide.md`.

---

## 1) Deux façons d’ajouter des ops

### A) Ops locales (dans le projet)

Tu crées un module Python dans ton projet (ex: `ops/local_ops.py`) et tu l’ajoutes dans `blockbus.toml` :

```toml
[ops]
modules = [
  "ops.local_ops",
]
```

Puis tu écris des ops via le décorateur `@op("name")`.

### B) Ops installables (plugins)

Tu publies/installe un package Python qui expose des entry points `blockbus.ops`.

Pour générer un squelette complet :

```bash
blockbus craft plugin my_pack --op web.crawl --op web.extract
cd my_pack
pip install -e .
```

---

## 2) Inspecter les ops via le CLI

Lister :

```bash
blockbus ops list
blockbus ops list --json
```

Voir la spec d’un op (si disponible) :

```bash
blockbus ops spec llm.chat
blockbus ops spec llm.chat --out llm.chat.spec.json
```

Générer une doc auto des ops installées :

```bash
blockbus ops doc --out docs/generated_ops.md
```

Générer un JSON schema (autocomplete/validation du YAML) :

```bash
blockbus ops schema --out docs/circuit_op_schema.json
```

---

## 3) Doctor : trouver les ops manquantes et scaffolder

### Sur un graph no-code (graph.json)

```bash
blockbus graph doctor --graph graphs/foo.json
```

Option : écrire un graph auto‑corrigé (ports/gates quand non ambigu) :

```bash
blockbus graph doctor --graph graphs/foo.json --autofix
```

Créer des stubs locaux (dev rapide) :

```bash
blockbus graph doctor --graph graphs/foo.json --craft-local
```

Scaffolder un plugin pack (pack installable) :

```bash
blockbus graph doctor --graph graphs/foo.json --craft-plugin-out ./plugins --craft-plugin-name bb_ext
```

### Sur un circuit YAML (regime 1)

```bash
blockbus doctor --graph --circuit circuits/foo.yaml
```

Option : écrire un graph auto‑corrigé :

```bash
blockbus doctor --graph --circuit circuits/foo.yaml --autofix
```

---

## 4) Ports, gates, Repair Engine (résumé)

Pour que l’UI et les gates fonctionnent bien, un op devrait idéalement avoir une **OpSpec** :
- `inputs_schema` (params)
- `in_ports` / `out_ports` (contrats)

Le gate recommandé est `port_contract` :
- il vérifie la compatibilité (kinds/schemas)
- et peut (optionnellement) **réparer** un message via le Repair Engine

Voir :
- `docs/spec/ports_gates_v1.md`
- `docs/spec/repair_engine_v1.md`
