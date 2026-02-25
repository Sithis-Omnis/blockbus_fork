# Transducers v1 (adapters)

Définition
----------
Un **transducer** est un op `transduce.*` dont le rôle est de convertir / projeter un Message M vers une autre représentation **sans changer le kernel**.

Principes
---------
- Les transducers sont des **ops** (pas des tools).
- Ils respectent la philosophie : **gates = contrats**, **Message M = transport**.
- Leur output peut utiliser des **schemas d’extension** (ex: `data.text/v1`).

v21-A : `transduce.to_text`
-------------------------
- Entrée : lit le `MessageBundle` courant (par défaut le primary), ou un channel via `input` (ex: `out.result`).
- Sortie :
  - retourne `{text: ...}`
  - trace un message structured `data.text/v1` sur le channel `out`
  - option : `set_output=true` écrit aussi `output.text`.

Ports (OpSpec)
--------------
- `in` accepte : `llm.output/v1`, `tool.result/v1`, `error.report/v1`, `data.text/v1`.
- `out` émet : `data.text/v1`.

UI : insertion 1-hop
--------------------
L’UI peut suggérer d’insérer un transducer entre deux nodes si :
- aucun contrat direct n’est trouvé entre `(src_port → dst_port)`
- un transducer possède `in` compatible avec le schema source
- et `out` compatible avec le schema destination.

Cette insertion est **confirmée** par l’utilisateur.


v22 : `transduce.parse_json`
---------------------------
- Objectif : convertir une chaîne JSON (obtenue via la *vue texte* d’un Message M) en message structured `data.json/v1`.
- Entrée : même sélection de channel que `transduce.to_text` (`input`/`channel`, sinon primary).
- Paramètres : `on_fail = error|empty|raise` (par défaut `error`).
- Sortie :
  - succès : trace `data.json/v1` `{value: <obj>, ok: true}` (primary)
  - échec : trace `error.report/v1` (ou `data.json/v1` vide si `empty`).

Ports (OpSpec)
--------------
- `in` accepte : `data.text/v1`, `llm.output/v1`, `tool.result/v1` (tout ce qui peut produire une vue texte).
- `out` émet : `data.json/v1` (ou `error.report/v1`).

UI : insertion multi-hop (chaîne)
--------------------------------
L’UI peut désormais suggérer d’insérer une **chaîne** de transducers (jusqu’à 2 hops) si aucun contrat direct n’est trouvé.

- Recherche best-effort sur les transducers présents dans le catalog (`transduce.*` ou category=Transducers).
- Exemple : `llm.output/v1` → `transduce.to_text` → `data.text/v1` → `transduce.parse_json` → `data.json/v1`.

Cette insertion reste **confirmée** par l’utilisateur et n’altère pas le runtime : ce sont des nodes/edges supplémentaires dans le graphe no-code.
