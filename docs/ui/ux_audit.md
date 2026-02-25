# Audit UX BlockBux Studio

## A) Carte des flux (dataflow)

### UI State (Frontend)
- **nodes/edges**: Représentation ReactFlow du graphe. Format JSON proche du "Message M" (WireGraph).
- **uiPrefs**: Paramètres locaux (non-secrets) incluant les profils LLM et les variables.
- **catalog**: Liste des opérateurs disponibles avec leurs specs (ports, schemas).
- **selectedNode / selectedEdge**: Références aux éléments sélectionnés.

### Endpoints (Dev API Python)
1.  **GET /api/dev/project**:
    - **Source**: `blockbus.toml` (via `project_defaults`).
    - **Destination**: State UI (`uiPrefs.project`).
    - **Moment**: Au chargement initial de l'UI.
2.  **GET /api/dev/catalog**:
    - **Source**: Registry des ops (builtins + packs).
    - **Destination**: State UI (`catalog`).
    - **Moment**: Au chargement initial.
3.  **POST /api/dev/run**:
    - **Payload**: `{ graph, input_text, blocks, ... }`.
    - **Destination**: Runtime BlockBus (Python).
    - **Moment**: Au clic sur "Run".
4.  **GET/POST /api/dev/blocks**:
    - **Source/Destination**: `.blockbus/blocks.json`.

### Cycle de modification
- **Édition d'un champ**: Modifie le state local (`nodes`). Non persisté sur disque sauf via "Save" explicite ou export.
- **Run**: Envoie le graphe actuel à l'API.

---

## B) Incohérences / Points de confusion

1.  **Input vs Entry vs Out bindings**:
    - **Input**: Le terme est utilisé pour le node `input.user_text` (qui fournit une valeur au démarrage) ET pour l'interpolation `$input.text`. Confusion sur "qui gagne".
    - **Entry**: Le point d'entrée du graphe (`entry` dans le JSON). Actuellement un champ texte libre, propice aux erreurs de saisie (id inexistant).
    - **Out bindings**: `out: { key: path }`. L'utilisateur ne comprend pas que cela écrit DANS l'environnement (`env`) pour les nodes suivants.
2.  **Wiring Assistant**:
    - Les scores sont invisibles. On ne sait pas pourquoi `transduce.extract` est proposé avant un autre.
    - Pas de visibilité sur les schemas compatibles lors du survol d'une suggestion.
3.  **Profils LLM**:
    - Les valeurs héritées (ex: `temperature`, `model`) ne sont pas visibles dans l'éditeur du node s'ils ne sont pas surchargés localement. On est "dans le noir" sur ce qui sera vraiment envoyé au LLM.

---

## C) Bugs observés

1.  **Saut de sélection**:
    - Lors de l'édition d'un champ JSON (params), `setNodes` est appelé. Si la clé `key` utilisée dans la liste React n'est pas stable ou si le focus est perdu lors du re-render, l'expérience est dégradée.
    - Hypothèse: `selectedNode` est parfois mis à jour avec une référence d'objet qui ne correspond plus à celle présente dans `nodes`, ou ReactFlow re-scroll/re-focus.
