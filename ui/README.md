# BlockBus UI (prototype no-code)

Ce dossier contient une UI *optionnelle* (client) pour éditer un `graph.json` no-code et lancer BlockBus via CLI.

## Prérequis
- Node.js 18+ (recommandé 20+)
- BlockBus installé et disponible dans le PATH (`blockbus`)

## Démarrer

```bash
cd ui
npm install
npm run dev
```

Ouvre ensuite http://localhost:5173

## Palette d'ops (catalogue)

Génère un catalogue depuis un projet BlockBus (à la racine de ton projet) :

```bash
blockbus catalog export --project . --out ui_catalog.json
```

Puis, dans l'UI, charge `ui_catalog.json` via le panneau de gauche.

## Exécuter un graph

L'UI exporte `graph.json` (+ `layout.json` facultatif). Pour exécuter (depuis la racine du projet, là où se trouve `blockbus.toml`) :

```bash
blockbus graph run --path . --graph graph.json --export --run-id <run_id>
```

L'UI peut aussi générer un `run_command.txt`.

### Option : run directement depuis l'UI (dev only)

Le navigateur ne peut pas lancer Python/CLI directement. Pour un run "in-UI", démarre la **Dev API** dans ton repo :

```bash
blockbus ui dev-api --path . --allow-run
```

Puis, dans l'onglet **Run**, coche la case DEV et clique **Run now**.

## Gates : port_contract

Si un op a des `out_ports` et le suivant des `in_ports` compatibles (par schéma), l'UI peut auto-ajouter une gate :

```json
{ "type": "port_contract", "mode": "block" }
```

Tu peux aussi cliquer **Auto-gate port_contract** dans l'éditeur d'edge.

## Fonctions UI (MVP)

- **Clean workflow** : réinitialise le graphe (sans toucher aux paramètres projet)
- **Reset tout** : réinitialise graphe + préférences UI + paramètres projet
- **Undo / Redo** : boutons ↶/↷ + raccourcis **Ctrl/Cmd+Z**, **Ctrl/Cmd+Y**, **Ctrl/Cmd+Shift+Z**
- **Nodes lisibles** : texte dans les blocs (label, catégorie, op)
- **Aide au survol** : aperçu dans la palette + tooltips
- **Params préremplis** : bouton **Préremplir** (depuis `inputs_schema` si disponible)
- **Styles par module** : bordures/couleurs par catégorie (éditables via ✎ sur l'en-tête)
- **Paramètres projet** : page dédiée (profils LLM `llm.main`, `llm.router`, … + variables) exportables
