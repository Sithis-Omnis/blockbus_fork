# 11 — Blocks (macros) : réutiliser des sous-graphes dans l’UI

BlockBus permet de **réutiliser** un sous-ensemble d’un workflow UI sous forme de **Block** (macro).

Un Block est un **sous-graphe stocké** (nodes + edges + layout). Dans l’UI, il apparaît comme un élément réutilisable dans la palette. Au moment de l’exécution, BlockBus **déplie** le Block en un graphe d’ops “normal” (ops atomiques), puis exécute ce graphe.

L’objectif est simple : accélérer le no‑code sans perdre la lisibilité ni la testabilité du workflow.

---

## Créer un Block depuis une sélection

1. Dans l’UI (vue *Workflow*), sélectionne plusieurs nodes.
2. Clique sur **Build Block (from selection)**.
3. Donne un nom au Block.

Résultat :
- L’UI enregistre la définition du Block.
- Le sous-graphe sélectionné est remplacé par un node `block.use` qui référence ce Block.

---

## Utiliser un Block

Dans la colonne de gauche, section **Blocks**, tu peux :

- Cliquer sur un Block pour l’ajouter au canvas (node `block.use`).
- Connecter ses ports d’entrée/sortie comme n’importe quel autre node.

Chaque `block.use` possède un paramètre :

```json
{
  "name": "MonBlock"
}
```

---

## Modifier un Block (déplier / replier)

Un Block est **éditable** :

1. Dans la section Blocks, ouvre l’éditeur du Block.
2. L’UI affiche le sous-graphe interne (nodes/edges/layout).
3. Modifie librement.
4. **Save** pour enregistrer, ou **Cancel** pour annuler.

Remarque : l’édition modifie **la définition** du Block, et donc tous les `block.use` qui l’utilisent (au prochain run).

---

## Sauvegarde / export

Quand tu exportes un workspace depuis l’UI, les Blocks sont exportés dans un fichier `blocks.json` (en plus du `graph.json`, `layout.json`, `ui_prefs.json`).

Format (registry) :

```json
{
  "MonBlock": {
    "version": 1,
    "name": "MonBlock",
    "graph": { "version": 1, "entry": "...", "nodes": [...], "edges": [...] },
    "layout": { "version": 1, "nodes": {"id": {"x": 0, "y": 0}} },
    "io": {
      "inputs": [{"name": "in", "node": "n1", "port": "in"}],
      "outputs": [{"name": "out", "node": "n9", "port": "out"}]
    }
  }
}
```

---

## Exécution (run)

Quand tu cliques **Run** (ou via `blockbus graph run`), BlockBus :

1. Charge le graph.
2. Charge les Blocks (depuis le workspace envoyé par l’UI ou depuis le projet).
3. Déplie les `block.use` en un graphe “pur ops”.
4. Exécute le graphe.

Les Blocks peuvent être chargés depuis :

- `<project>/.blockbus/blocks.json`
- `<project>/blocks.json`
- `<project>/blocks/*.json`

---

## Limites (MVP)

- Pas de récursion infinie : l’expansion a une profondeur maximale.
- Les IO d’un Block sont définis par son mapping `io.inputs/io.outputs`.
- Les gates restent des éléments **d’arête** (edge) : un Block ne “cache” pas une politique d’exécution.
