# Fusion v24 (base v23a5 + packs/allowlist de v22C)

Objectif
- Garder les gains v23a5 (kernel simplifié, ingress.join, transducers, link_suggest/autofix, meilleure sérialisation Message)
- Réintroduire le sous-système "packs" de v22C (installation + registry + lockfile + allowlist) pour un contrôle fin du chargement des plugins.

Ce qui a été ajouté / réintroduit
- `src/blockbus/packs/` (discovery/install/registry/sources/verify)
- Support `plugins.allow` dans `blockbus.toml` (allowlist des entrypoints) via `Project.plugin_allow`
- Filtrage `allow=` sur le chargement des entrypoints:
  - tools (`blockbus.tools`)
  - schemas (`blockbus.schemas`)
  - ops (`blockbus.ops`)
  - ui (`blockbus.ui`)
- CLI: `blockbus packs ...`
  - `blockbus packs list|install|enable|disable|verify`
  - `blockbus packs registry list|add|remove`
  - `blockbus packs registry sources list|add|remove|refresh`
  - alias: `blockbus install ...` -> `blockbus packs install ... --enable`

Lockfile et dossiers
- Lockfile: `.blockbus/plugins.lock.json`
- Registry local: `.blockbus/registry.json`
- Registry sources: `.blockbus/registry_sources.json`
- Cache: `.blockbus/cache/registry_sources/`

Note
- Par défaut (sans `plugins.allow`), le chargement des plugins reste permissif (comportement v23a5).
- Dès qu'une allowlist existe, le runtime devient fail-closed sur les entrypoints: seuls ceux listés sont chargés.
