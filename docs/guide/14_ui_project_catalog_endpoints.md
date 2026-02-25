# UI — catalogue “réel du projet” + defaults (profiles/tools)

## Problème

L’UI embarquée doit être utilisable par un non-codeur, et elle doit pouvoir :

- afficher le **catalogue réel** du projet (builtins + plugins),
- préremplir les champs essentiels depuis la config projet,
- proposer un “reset vers defaults de l’env/profil”,
- sans demander à l’utilisateur d’exporter un `ui_catalog.json` à la main.

## Solution v28-C2

Quand tu lances :

```bash
blockbus up
```

Le backend sert désormais (en plus de `/api/dev/run`) :

- `GET /api/dev/catalog`
- `GET /api/dev/project`

Ces endpoints ne révèlent **aucun secret** (jamais de clé API), uniquement :

- le catalogue UI (`build_ui_catalog(Project.load(...))`)
- les defaults projet utiles (`llm.profiles`, `default_profile`, `tools.profiles`, `plugins.allow`, chemins)

## Formats

### `GET /api/dev/catalog`

Réponse :

```json
{
  "ok": true,
  "catalog": { "ops": [...], "tools": [...], "schemas": [...] },
  "project_defaults": {
    "llm": { "default_profile": "main", "profiles": { ... } },
    "tools": { "profiles": { ... } },
    "plugins": { "allow": [ ... ] }
  }
}
```

### `GET /api/dev/project`

Réponse :

```json
{
  "ok": true,
  "project": { ... mêmes defaults ... }
}
```

## Frontend : comportement

- Au démarrage, l’UI essaie d’abord `GET /api/dev/catalog`.
- Si ce n’est pas disponible, elle retombe sur `/ui_catalog.default.json` (catalog baked).

## Pourquoi c’est bien

- “Run réel = Python” reste inchangé.
- UI = overlay, mais **le projet reste source de vérité** pour les specs et profiles.
- La même UI marche en mode “packagé” et en mode “dev”.

---

## (v28-C3) UI hints

`GET /api/dev/catalog` inclut désormais un champ `ui_hints` (schema `ui.hints/v1`) pour piloter :
- normal vs expert (gates cachées en normal)
- champs essentiels à afficher en mode simple
- mapping des defaults (profil/projet) pour permettre un reset propre

Voir : `docs/guide/15_ui_hints.md`.

