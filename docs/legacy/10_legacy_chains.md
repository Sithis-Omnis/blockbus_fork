# 04 — Chains et “enchaînements”

Cogstack a des *Chains* plus structurées (RR‑SW, PVM‑lite) pour des usages avancés :
- multi‑pass (router → reflexive → strict → writer)
- critic/gate plus systématique
- traces et politiques plus riches

**Mais** : on ne force pas l’utilisateur à les adopter.

Recommandation pratique :
- Pour démarrer : `Stack + blocks`
- Quand un enchaînement devient récurrent : l’encapsuler dans une `Chain` (macro‑brique)
- Puis la réutiliser comme un Block (même signature)

(Le répertoire `blockbus/chains/` est conçu comme “catégorie des enchaînements”.)
