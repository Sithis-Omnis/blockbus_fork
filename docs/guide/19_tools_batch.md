# tools.batch

`tools.batch` est un op builtin **compositionnel** : il orchestre plusieurs appels de tools via le `ToolHub`, sans “posséder” de capacité externe.

Objectif : éviter les graphes spaghetti quand on veut appeler plusieurs tools (OSINT, extraction, multi-API, etc.) et obtenir un résultat agrégé **inspectable** (`data.json/v1`) qui se combine naturellement avec `output.json`.

## Paramètres

- `calls` *(requis)* : liste de calls `{name, args, profile?, id?}`
  - `name` : nom du tool
  - `args` : dict des args
  - `profile` : nom de profile tools (résolu via `tools.profiles.<name>`)
  - `id` : identifiant stable (sinon index)
- `mode` : `sequential` (défaut) ou `parallel`
- `parallel` : nombre de workers (défaut 1, cap à 8)
- `stop_on_error` : bool (défaut false). Si true, **force** `mode=sequential` (sémantique explicite).
- `emit_per_item` : bool (défaut true) — trace `tool.call/v1` et `tool.result/v1` par item
- `aggregate` : bool (défaut true) — émet un `data.json/v1` agrégé
- `set_primary` : `aggregate` (défaut) | `last_result` | `none`
- `select_result_path` : chemin optionnel (safe path) **relatif** au payload `tool.result/v1` pour résumer le résultat.
  - exemple : `"result.items[0].title"`

## Sorties et trace

Quand `emit_per_item=true` :
- `tool.call/v1` sur `out.call.<id>` (et `out.call` pour “dernier call”)
- `tool.result/v1` sur `out.result.<id>` (et `out.result`)

Quand `aggregate=true` :
- `data.json/v1` sur `out` avec payload :

```json
{
  "value": {
    "ok": true,
    "count": 2,
    "items": [
      {"id":"0","name":"echo","ok":true,"elapsed_ms":3,"result":{"x":1}},
      {"id":"1","name":"echo","ok":true,"elapsed_ms":2,"result":{"x":2}}
    ]
  },
  "ok": true
}
```

## Exemple (YAML, Régime 1)

```yaml
steps:
  - op: tools.batch
    params:
      calls:
        - id: a
          name: echo
          args: {x: 1}
        - id: b
          name: echo
          args: {x: 2}
      mode: sequential
      aggregate: true
      set_primary: aggregate
  - op: output.json
    params:
      select: primary
      overwrite: true
```

## Exemple (Python, Régime 2)

```python
from blockbus.ir import Graph

g = Graph()

g.add_node("batch", "tools.batch", {
  "calls": [
    {"id": "a", "name": "echo", "args": {"x": 1}},
    {"id": "b", "name": "echo", "args": {"x": 2}},
  ],
  "mode": "sequential",
  "aggregate": True,
  "set_primary": "aggregate",
})

g.add_node("out", "output.json", {"select": "primary", "overwrite": True})

g.add_edge("batch", "out", src_port="out", dst_port="in")
```

## Bonnes pratiques

- Préférer `mode=sequential` par défaut (déterminisme, debug).
- Utiliser `select_result_path` pour réduire le bruit (ex: extraire un champ stable).
- Combiner avec `transduce.extract` si tu veux un sous-format `data.text/v1` par-dessus l’agrégat.

