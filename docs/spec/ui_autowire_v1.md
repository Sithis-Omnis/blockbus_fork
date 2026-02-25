# UI Auto-Wire v1 (best-effort)

Objectif
--------
Rendre l’éditeur graphique **assisté** : lorsque l’utilisateur crée une edge (ou applique une suggestion), l’UI peut préremplir certains champs (`out`, `from_env`, `user_prompt`, etc.) afin que le circuit devienne exécutable plus vite.

Principes
---------
- **Non-normatif** : l’auto-wire est une aide, pas une règle du runtime.
- **Non destructif** : si un champ est déjà rempli (non vide), l’UI ne l’écrase pas.
- **Best-effort** : basé sur heuristiques (nom d’op, ports, keys usuelles comme `text`/`result`).

Heuristiques actuelles (v23)
---------------------------

### 1) Source → variable stable

L’UI ajoute (si absent) un mapping `out` sur le node source vers `vars.<nodeId>.<mainKey>`.

`mainKey` dépend de l’op et du port source :
- port `out.result` → `result`
- port `out.<name>` → `<name>`
- sinon (fallback par op) :
  - `llm.*` → `text`
  - `prompt.*` → `text`
  - `memory.search` → `text`
  - `tools.call` → `result` (note : `tools.call` peut aussi exposer des clés typées top-level selon ToolSpec)
  - `guards.json_parse` → `json`
  - `transduce.*` → `text` (ou `value` selon transducer)

### 2) Destination → préremplissage par op

- `llm.prompt` : `from_env = "vars.<srcId>.<key>"`
- `llm.chat` : `user_prompt = "$vars.<srcId>.<key>"`
- `memory.search` / `memory.embed_search` / `memory.hybrid_search` : `query = "$vars.<srcId>.<key>"`
- `memory.add` / `memory.embed_add` : `text = "$vars.<srcId>.<key>"`
- `prompt.save` : `from_env = "vars.<srcId>.<key>"`
- `prompt.edit` : `from_env = "vars.<srcId>.<key>"`
- `prompt.compose` : ajoute une part `{"env": "vars.<srcId>.<key>"}` dans `parts[]` (si absente)
- `guards.json_parse` : `source = "vars.<srcId>.<key>"`
- `tools.call` : `args.prompt = "$vars.<srcId>.<key>"` (convention)
- `transduce.to_text` / `transduce.parse_json` : si le port source n’est pas `out`, `input = "<src_port>"` (sélection de channel MessageBundle)
- `output.text` : mapping direct du source vers `output.text`

Paramètres UI
-------------
Dans `UiPrefs.dev`:
- `autoWire` : active/désactive l’auto-wire

Limites connues
---------------
- L’auto-wire n’infère pas un mapping complet `in/out` pour tous les ops.
- Sur insertion automatique de nodes (transducers / chain), l’auto-wire est **conservateur** et peut nécessiter un ajustement manuel.
