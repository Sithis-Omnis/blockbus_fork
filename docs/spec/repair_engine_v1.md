# Repair Engine v1 (gates adaptatives)

Objectif : lorsqu’un `port_contract` échoue, tenter une **réparation** du message au lieu de bloquer.

Le Repair Engine est un composant **optionnel** et **indépendant** des tools.

---

## 1) Modes

- `deterministic` : local, sûr, best-effort (ex : `text` JSON → `structured`)
- `pydantic` : comme deterministic, mais exige que `Project.schemas` connaisse le schéma attendu et valide strictement
- `llm` : si un LLM est présent **et explicitement activé**, demande au LLM de produire un JSON dict, puis reconstruit un `structured`

Important (sécurité) : en mode `llm`, l’INPUT est traité comme **donnée non fiable** ; le modèle ne doit pas suivre d’instructions contenues dans l’input.

---

## 2) Activation côté gate

```yaml
- gate:
    type: port_contract
    mode: adapt
    repair_mode: pydantic   # deterministic|pydantic|llm
    repair:
      llm: true            # requis pour autoriser llm
```

---

## 3) Traçabilité

Une réparation réussie :
- met à jour `state._bb.last_message` avec un **wire envelope** (`{core, ext}`)
- ajoute le message réparé à `state.trace`
- émet des events `gate.repair` / `gate.repair.llm.*` si un `event_sink` est actif
