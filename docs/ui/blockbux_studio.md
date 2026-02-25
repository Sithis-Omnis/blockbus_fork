# BlockBux Studio (UI/UX BlockBus) — Manuel + API + Extension Guide

> Objectif : rendre BlockBus **power user** et **accessible**, sans casser la philosophie du projet :
> - le **graphe IR** reste la vérité,
> - l’UI est une **vue + éditeur** + **assistant de câblage** + **observatoire de run**,
> - les transformations “magiques” sont évitées (preview/diff/undo),
> - les capacités dangereuses (write/run) sont **gated** et opt-in.

Ce document décrit :
1) un manuel utilisateur complet (Normal / Expert / API)
2) chaque fonctionnalité UI et son fonctionnement précis
3) chaque endpoint backend utilisé par l’UI (contrat request/response)
4) les mécanismes spécifiques UI (autoWire, macroblocks, undo/redo, etc.)
5) points à surveiller
6) comment modifier l’UI / intégrer de nouveaux items (ops/tools/packs/blocks/viewers)

---

## 1) Manuel utilisateur

### 1A) Mode “Utilisateur normal”
Le mode normal vise : **assembler vite** sans manipuler des gates.

#### Démarrage
- Lancer l’UI :
  - `blockbus ui serve --path .`
- (Optionnel) Activer l’exécution depuis l’UI (DEV API) :
  - `blockbus ui dev-api --path . --allow-run`
  - Dans l’UI, onglet **Run**, cocher `DEV: je comprends…` puis cliquer **Run now**

#### Construire un workflow
- Aller sur **Workflow**
- Ajouter des nodes depuis la palette (catégories à gauche)
- Connecter des nodes en tirant une edge
  - si compatible : une edge est ajoutée
  - si incompatible : l’UI propose une **suggestion** (transducer) (si activé)

#### Wiring Assistant (suggestions)
- Ouvrir “Suggestions” (bouton)
- Choisir le mode :
  - `Selected source` (suggère sorties d’un node sélectionné)
  - `Selected target`
  - `All`
- En mode normal :
  - **pas de gates**
  - l’UI fait un **autoWire** best-effort (préremplissage de params quand possible)
- Appliquer une suggestion :
  - Preview optionnelle : confirme “+N nodes, +M edges”
  - Undo/Redo possible immédiatement

#### Blocks (macroblocks)
- Créer un block depuis une sélection :
  - sélectionner plusieurs nodes → “Build Block from selection”
- Insérer un block :
  - ajouter un node `block.use` avec `name: <block>`
- Déplier un block :
  - sélectionner `block.use` → **Expand inline** (undoable)
  - le graphe devient un sous-graphe d’ops atomiques

#### Run + Outputs Studio
- Onglet **Run**
- Entrer `input_text` puis **Run now**
- Utiliser **Outputs Studio** :
  - **Text** : `output.text`
  - **JSON** : inspecteur JSON (arbre) + click-to-extract
  - **Table** : table si `output.json` (Array<Object>)
  - **Messages** : liste des `kernel.message`
  - **State** : dump complet du state retourné

Click-to-extract (normal) :
- sélectionner un message (onglet JSON → source `last message`)
- cliquer un champ dans l’arbre
- bouton **Insert → output.text** ou **Insert → output.json**
- l’UI insère :
  - `transduce.extract(path=..., as=...)` + `output.text/json`
  - + edges
  - undoable

---

### 1B) Mode “Utilisateur expert”
Le mode expert vise : **contrats explicites** (ports + gates), compréhension totale, debugging.

#### Activer mode expert
- Settings → Editor → `nodeMode = expert`
- Wiring Assistant → `Expert: gates auto` (sur suggestions)

#### Edges & gates
- En expert, lors de suggestions ou certaines connexions :
  - l’UI peut ajouter `gateText` (JSON) sur l’edge : `port_contract` (fail-closed)
- L’UI ne force pas les gates : c’est opt-in via toggles.

#### Diff détaillé (suggestions)
- Activer “Diff details” dans le panneau Suggestions :
  - affiche nodes/edges estimés + gates approximées
  - donne une lecture “patch mental” avant application

#### Timeline navigable
- Dans **Run**, si events présents :
  - Timeline scrollable filtrable (texte + type)
  - clic = jump à l’event + highlight

---

### 1C) API (usage “power user”)
L’UI consomme la Dev API, mais tu peux l’utiliser pour tes outils :

- Récupérer le catalogue réel :
  - `GET /api/dev/catalog`
- Lancer un run :
  - `POST /api/dev/run` (nécessite `X-BlockBus-Dev-Run: 1` et `--allow-run`)
- Lister packs :
  - `GET /api/dev/packs`
- Lire/écrire blocks :
  - `GET /api/dev/blocks`
  - `POST /api/dev/blocks` (nécessite `X-BlockBus-Dev-Write: 1` et `allow_write_artifacts=True`)

---

## 2) Fonctionnalités UI (détails)

### 2.1 Workflow canvas
- ReactFlow : nodes (OpNode) + edges
- Ports dynamiques :
  - d’après `OpSpec.in_ports/out_ports`
  - `block.use` : ports dérivés de `blocks[name].io`
  - `tools.call` : out ports supplémentaires depuis ToolSpec.outputs

**Folding des noeuds structurels (`kernel.*`)**
- En **mode Simple**, l’UI “plie” certains noeuds structurels générés par le lowering (vue-only) pour garder le graphe lisible.
- Actuellement pliés : `kernel.parallel_*` (affiché comme `fold.parallel`) et `kernel.fanin` (affiché comme `fold.fanin`).
- Les noeuds `fold.*` sont **non connectables** / non éditables en Simple : passe en **Expert** pour inspecter/éditer le wiring interne (les vrais `kernel.*`).
- Le folding est **purement UI** : l’IR export/import et le runtime ne changent pas.


### 2.2 Inspector (node)
- Édition `paramsText` (JSON) + template automatique via JSONSchema (`inputs_schema`)
- Préremplissage :
  - `llm.chat/llm.prompt`: profile default + temperature/max_tokens/system (si dispo)
  - `tools.call`: profile unique si un seul tool profile est défini

### 2.3 Suggestions (Wiring assistant)
- Calcul : compatibilité ports (schemas/kinds), puis chain ≤ N (default 2)
- Application :
  - mode normal : insertion nodes + edges, **sans gate**
  - mode expert : insertion nodes + edges + gate `port_contract` si applicable
- Preview :
  - plan : `planSuggestion` / `planSuggestions` (counts)
  - diff details : affiche edges conceptuelles + nodes chain

### 2.4 Outputs Studio
- Tabs :
  - Text / JSON / Table / Messages / State
- JSON viewer :
  - `JsonTreeView` (arbre, path stable)
  - click-to-extract :
    - stocke `{path,value,node_id}`
    - insère `transduce.extract` entre `source node` et `output.*`

### 2.5 Timeline enrichie
- Affiche une liste filtrable des events
- Jump index (runIndex)
- Highlight : node actif, nodes touchés, dernier message

### 2.6 Packs manager
- Liste packs (dist canonique)
- Badges capabilities
- Provenance best-effort :
  - counts ops/schemas par `origin.dist` (catalog)
- Actions UX :
  - copy commandes CLI enable/disable
  - copy JSON pack

### 2.7 Blocks library
- Blocks UI : dictionnaire `blocks`
- Load/Save :
  - `GET /api/dev/blocks`
  - `POST /api/dev/blocks` (write gated)
- Expand inline :
  - remplace `block.use` par sous-graphe
  - id prefix `nodeId__inner`
  - rewire IO
  - undoable

---

## 3) Backend API (endpoints)

> Tous les endpoints ci-dessous sont servis par :
> - `blockbus ui dev-api` (Dev-only HTTP bridge)
> - `blockbus ui serve` (static UI + dev API optionnelle selon options)

### 3.1 `GET /api/dev/ping`
**Response**
```json
{ "ok": true, "ts": "2026-02-24T..." }
```

### 3.2 `GET /api/dev/catalog`
Retourne le catalogue “réel” (builtins + plugins allowlist) + defaults + ui_hints.

**Response**
```json
{
  "ok": true,
  "catalog": { "ops": [...], "tools": [...], "schemas": [...] },
  "project_defaults": { "llm": {...}, "tools": {...}, "plugins": {...} },
  "ui_hints": { "schema": "ui.hints/v1", ... }
}
```

### 3.3 `GET /api/dev/project`
**Response**
```json
{ "ok": true, "project": { ...project_defaults... } }
```

### 3.4 `GET /api/dev/packs`
Liste des distributions (dist) contenant entrypoints BlockBus.

**Response**
```json
{
  "ok": true,
  "packs": [
    {
      "dist": "blockbus-http",
      "enabled": true,
      "version": "0.1.0",
      "homepage": "...",
      "capabilities": ["network"],
      "provides": {"tools": true, "ops": false},
      "pack_ids": ["http"],
      "entrypoints_by_group": { "blockbus.tools": ["http"], "blockbus.pack": ["http"] }
    }
  ]
}
```

### 3.5 `GET /api/dev/blocks`
Charge les macroblocks projet (fusion fichiers + `.blockbus/blocks.json`).

**Response**
```json
{ "ok": true, "blocks": { "...": { "graph": {...}, "io": {...} } }, "write_enabled": true }
```

### 3.6 `POST /api/dev/blocks`
Sauvegarde `blocks` dans `<project>/.blockbus/blocks.json`.

**Headers**
- `Content-Type: application/json`
- `X-BlockBus-Dev-Write: 1` (si require_header=True)

**Body**
```json
{ "blocks": { "...": {...} } }
```

**Response**
```json
{ "ok": true, "written": "/abs/path/.blockbus/blocks.json" }
```

### 3.7 `POST /api/dev/run`
Exécute un graph (dev only), export artifacts optionnel.

**Headers**
- `Content-Type: application/json`
- `X-BlockBus-Dev-Run: 1` (si require_header=True)

**Body**
```json
{
  "graph": { "version": 1, "entry": "...", "nodes": [...], "edges": [...] },
  "blocks": { "...": {...} },          // optional
  "input_text": "...",
  "export": true,
  "run_id": "YYYYMMDD_hhmmss",
  "edge_strategy": "first"
}
```

**Response**
```json
{
  "ok": true,
  "run_id": "...",
  "run_dir": "runs/<id>",
  "output": "...",          // output.text
  "output_json": {...},     // output.json
  "events": [...],
  "state": {...},
  "issues": [...]
}
```

---

## 4) Mécanismes spécifiques UI (à connaître)

### 4.1 autoWire (UI convenience)
Quand activé, l’UI tente de préremplir :
- `out` mappings vers `vars.<nodeId>.<key>`
- `llm.chat.user_prompt` via `$vars...`
- `llm.prompt.from_env` via `vars...`
- `output.text/json` via `out` mapping (ou via edges)

### 4.2 autoPortContract (expert)
En mode expert + autoPortContract :
- l’UI tente d’ajouter un `gateText` JSON `port_contract` sur une edge.

### 4.3 Macroblocks
- Persistés côté UI (workspace) et optionnellement côté projet (`/api/dev/blocks`)
- Dépliés avant exécution côté backend (dev run) via `expand_blocks_in_graph_dict`.

### 4.4 Undo/Redo
- Tout “apply suggestions”, “expand inline”, “insert extract” pousse un snapshot unique.
- Keyboard : Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z, Ctrl/Cmd+Y.

### 4.5 Sécurité dev-only
- /run : nécessite `--allow-run` + header (par défaut)
- /blocks POST : nécessite `allow_write_artifacts` + header write + arming UI

---

## 5) Points à surveiller

1) **Perf gros graphs** : la timeline liste max 800 items (filtrer conseillé).  
2) **Compat plugins** : le catalog peut changer selon allowlist ; provenance = best-effort.  
3) **Click-to-extract** : dépend des `kernel.message` events (node_id présent).  
4) **Sécurité** : ne jamais exposer Dev API sur le réseau ; rester sur `127.0.0.1`.  
5) **Éviter le “magique”** : privilégier preview + diff + undo ; éviter repair implicite en normal.
6) **Nodes structurels kernel.*** : certains constructs DSL (ex: `flow.parallel`) sont abaissés en nodes `kernel.parallel_*`.
   - En mode normal, c’est du "bruit" structurel : focalise-toi sur les ops métier.
   - La timeline peut afficher des events `kernel.parallel.*` (warning/init/commit) utiles au debug.

---

## 6) Comment modifier / intégrer de nouveaux items

### 6.1 Ajouter une nouvelle op (builtin ou plugin)
- Backend :
  - définir `OpSpec` (ports + inputs_schema)
  - fournir `BlockUIMeta` (label/category)
- UI :
  - rien à faire si `catalog` expose l’op : elle apparaît automatiquement dans la palette.

### 6.2 Ajouter une nouvelle catégorie UI
- Backend : `BlockUIMeta.category = "MaCat"`
- UI : `uiPrefs.categoryStyles["MaCat"] = {color, borderStyle}` (settings)

### 6.3 Ajouter un nouveau viewer Output (ex: image/audio)
- Ajouter un nouvel onglet dans Outputs Studio :
  - `outputsTab` enum + rendu conditionnel
- Source de données :
  - préférer un message `data.<type>/v1` (traçable)
  - sinon `state.output.<x>`

### 6.4 Ajouter un nouveau pack capability (fs/http/…)
- Pack : déclarer `capabilities` dans manifest
- UI :
  - Packs manager affichera automatiquement le badge capability
  - provenance s’appuie sur `origin.dist` du catalog

### 6.5 Étendre les suggestions
- Modifier scoring dans `computeEdgeSuggestions` (UI)
- Ajouter des heuristiques :
  - préférer `transduce.extract` vs to_text/parse_json
  - pénaliser les chaînes lossy
- Toujours garder preview + undo.

---

## Annexe : fichiers clés (repo)
- UI source : `ui/src/App.tsx`
- UI build : `ui/dist/*` → copié vers `src/blockbus/ui/static/*`
- Dev API : `src/blockbus/ui/dev_api.py` + `src/blockbus/ui/serve.py`
- Macroblocks backend : `src/blockbus/macroblocks.py`
- link_suggest backend : `src/blockbus/ir/link_suggest.py` (doctor/CLI)
