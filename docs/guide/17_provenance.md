# Provenance (v28-D1)

BlockBus est conçu pour être *greffable* : un même projet peut charger des **ops**, **tools**, **schemas** et **UI metadata** depuis plusieurs distributions Python (builtins, modules locaux, packs/plugins via entrypoints).

Cette itération introduit une notion simple mais très utile : **la provenance** (aka “who provides what”).

## Pourquoi c’est important

- **Audit / sécurité** : savoir quelle distribution a injecté quelles capacités.
- **UX** : afficher des tooltips “fourni par …” dans un palette UI.
- **Futur** : préparer des politiques de capabilities et des gates plus fines (sans casser le runtime).

Rappel : la provenance est **informative**. Elle ne change pas la sémantique d’exécution.

## Identité canonique : la dist name

L’identifiant stable recommandé est le **nom de distribution** (`ep.dist.name`).

- C’est le même token que les allowlists modernes (`plugins.allow`) et le lockfile (`plugins.lock.json`) cherchent à utiliser.
- Les noms d’entrypoints (`ep.name`) peuvent varier d’un groupe à l’autre pour une même distribution ; on évite donc de les utiliser comme identité principale.

## Format d’origine (OriginRef)

Chaque élément enregistré peut porter un objet `origin` (v28-D1) :

```json
{
  "dist": "blockbus",
  "group": "blockbus.ops",
  "ep_name": "myops"
}
```

- `dist` : nom de la distribution (identité préférée).
- `group` : groupe d’entrypoints (ex : `blockbus.ops`, `blockbus.tools`, `blockbus.schemas`, `blockbus.ui`) ou bien `builtin` / `local`.
- `ep_name` : nom de l’entrypoint dans ce groupe (best-effort).

Champs vides = information non disponible.

## Où la provenance est stockée

La provenance est stockée **comme metadata** dans les registries :

- `OperatorRegistry` (ops)
- `ToolHub` (tools)
- `SchemaRegistry` (schemas)
- `UIRegistry` (ui metadata)

Le runtime n’en dépend pas.

## Inspection via CLI

Résumé (counts) :

```bash
blockbus packs provenance --path .
```

En JSON (utile pour scripts / CI) :

```bash
blockbus packs provenance --path . --json
```

Inspection “catalog side” :

```bash
blockbus catalog provenance -p .
```

## Catalogue UI enrichi

Le payload exporté par `build_ui_catalog()` inclut désormais des objets `origin` :

- `ops[]` : `origin_kind` (legacy) + `origin` (nouveau)
- `tools[]` : `origin`
- `schemas[]` : `{uri, origin}`
- `ui` (dans chaque op si disponible) : un champ `origin` est injecté dans le dict sérialisé (sans modifier le schéma strict de `BlockUIMeta`).

Le champ `catalog_version` passe à `2`.
