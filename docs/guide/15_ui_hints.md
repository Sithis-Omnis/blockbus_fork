# UI hints versionnés (normal/expert + champs essentiels + reset)

`BlockUIMeta` (côté ops/plugins) est volontairement strict (`extra='forbid'`) : c’est bien pour la stabilité, mais l’UI a besoin d’indices supplémentaires pour offrir une UX *simple* sans perdre la rigueur.

Depuis v28-C3, BlockBus expose un objet **UI-only** versionné : `ui.hints/v1`.

Ce payload :
- n’est pas un Message M
- n’est pas validé par le SchemaRegistry
- est purement un contrat **UI ↔️ serveur**

---

## 1) Où c’est construit

- Backend : `src/blockbus/ui/hints.py`
- Exposé par : `GET /api/dev/catalog` (avec `catalog` + `project_defaults`)

---

## 2) Format `ui.hints/v1` (résumé)

```json
{
  "schema": "ui.hints/v1",
  "modes": {
    "normal": {"hide_edge_gates": true, "hide_categories": ["Repair"]},
    "expert": {"hide_edge_gates": false, "hide_categories": []}
  },
  "ops": {
    "llm.chat": {
      "essential_params": ["profile", "system", "user", "temperature", "max_tokens", "json_mode"],
      "advanced_params": ["messages", "from_env", "developer", "machine"],
      "defaults_from": {
        "profile": "project.llm.default_profile",
        "system": "profile.system",
        "temperature": "profile.temperature",
        "max_tokens": "profile.max_output_tokens",
        "json_mode": "profile.json_mode_default"
      }
    }
  }
}
```

---

## 3) Usage recommandé en UI

### Mode normal

- masque l’éditeur de gates (edges)
- affiche seulement `essential_params` dans les forms
- permet quand même d’exécuter le graph (run)

### Mode expert

- affiche l’éditeur de gates
- permet d’éditer le JSON brut des params
- expose des catégories avancées (Repair, transducers, etc.)

---

## 4) Reset vers defaults

L’UI ne devrait pas *forcer* les defaults dans le graph. La bonne logique :

- **valeur explicite** dans params = override
- **champ absent** = hérite du profil / projet

Donc “Reset” = supprimer le champ du JSON params.

---

## 5) Évolution

Si on change le format : on versionne (`ui.hints/v2`) et l’UI peut gérer les deux.

