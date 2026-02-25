# join_merge (v21-B2)

Ce mini-projet démontre un **fan-out + fan-in** minimal avec BlockBus.

- Fan-out : `edge_strategy="all"` (scheduler FIFO déterministe)
- Fan-in : gates `ingress.join` qui collectent des messages dans des slots
- Merge : op builtin `ingress.merge_text` qui concatène les textes et écrit `output.text`

Le graphe produit deux branches (`prompt.compose`) qui déposent leurs sorties (Message M) dans deux slots `a` et `b`. Le merge est exécuté **uniquement** lorsque les deux slots sont présents.

