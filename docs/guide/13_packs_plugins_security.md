# Packs & Plugins — identité canonique, lockfile, allowlist, sécurité

## Pourquoi cette doc

Le système de plugins BlockBus utilise des **entrypoints Python** dans plusieurs groupes :

- **blockbus.pack** (manifeste du pack)
- **blockbus.ops**
- **blockbus.tools**
- **blockbus.schemas**
- **blockbus.ui**

Dans la pratique, un même package Python (distribution) peut utiliser **des noms d’entrypoints différents** selon les groupes.
Si on s’appuie uniquement sur `ep.name` comme identifiant, on finit avec :

- un lockfile incohérent,
- une allowlist ambiguë,
- et des vérifications `packs verify` qui deviennent bruitées.

## Décision v28-C2

- **Identifiant canonique** : le **nom de distribution** (dist name, `ep.dist.name`) quand disponible.
- **Fallback** : le `pack_id` (le `ep.name` du groupe **blockbus.pack**).

Cette décision est “boring” — donc robuste.

## Ce que ça change côté utilisateur

### 1) `plugins.allow` (blockbus.toml)

On stocke **des noms de distributions** :

```toml
[plugins]
allow = ["blockbus-my-pack", "blockbus-extra-tools"]
```

> Note : `entrypoint_is_allowed` accepte déjà `ep.name` **ou** `ep.dist.name`.
> Donc allowlister une dist couvre tous ses entrypoints, même si les noms varient.

### 2) Lockfile `.blockbus/plugins.lock.json`

Les clés de `plugins` sont désormais (par défaut) des **dist names**.

#### Migration

Si tu as un lockfile / allowlist “ancienne génération”, utilise :

```bash
blockbus packs lock normalize --path .
blockbus packs allow-normalize --path .
```

### 3) Listing

```bash
blockbus packs list --path .
```

Affiche :
- `dist`
- `pack_id=[...]` (si dispo)
- (manifest package/version/capabilities)

## Outils CLI nouveaux

### Normaliser le lock

```bash
blockbus packs lock normalize --path .
```

- Ré-écrit les clés vers l’identité canonique.
- Préserve les anciennes clés dans `migrated_from`.
- Idempotent.

### Freeze (regénérer) le lock

```bash
blockbus packs lock freeze --path .
```

- Reconstruit `plugins.lock.json` depuis les packs installés.
- Best-effort (ne casse jamais un projet s’il manque des manifests).

## Capabilities policy (best-effort)

Les packs peuvent déclarer des `capabilities` (ex: `network`, `filesystem`, `subprocess`).

Optionnellement, un projet peut appliquer une politique :

```toml
[plugins]
capabilities_mode = "warn"  # warn|strict
# En strict, ces capabilities entraînent un blocage du chargement du pack
deny_capabilities = ["subprocess"]
```

- En mode `warn` : le pack est chargé, mais un warning est émis.
- En mode `strict` : les tokens allowlistés dont les capabilities intersectent `deny_capabilities` sont filtrés.

> Objectif : rendre la sécurité **auditable et explicite**, sans transformer BlockBus en sandbox.


## Remote registry sources & pip URL/VCS installs (fail-closed)

BlockBus peut, en option, utiliser :
- des **sources de registry** distantes (`blockbus packs registry sources add <id> https://...`)
- des installs `pip` non-indexées (URLs directes / VCS: `git+https://...`, ou `name @ https://...`)

Ces deux surfaces sont **désactivées par défaut** (fail-closed) pour éviter les surprises réseau / supply-chain.

### Activer explicitement (blockbus.toml)

```toml
[plugins]
# Autoriser le fetch de registries distantes (HTTPS uniquement par défaut)
allow_remote_registry = true
allow_remote_registry_http = false  # danger: http clair
allow_remote_registry_hosts = ["example.com", "registry.mycorp.local"]  # optionnel (recommandé)

# Autoriser l'installation de packs via specs pip non-indexées
allow_pip_url = false   # ex: "name @ https://..." ou "https://.../pkg.whl"
allow_pip_vcs = false   # ex: "git+https://.../repo.git"
```

### Comportement

- Si `allow_remote_registry=false` :
  - `packs registry sources refresh` ne fetch pas l’URL.
  - s’il existe un cache : il est utilisé (status `remote-disabled-using-cache:*`)
  - sinon : status `remote-disabled:*` (message clair)

- Si `allow_pip_url=false` / `allow_pip_vcs=false` :
  - `blockbus packs install <spec>` refuse l’opération avec un message explicite,
    même en `--dry-run` (objectif: rendre l’intention consciente et auditable).

