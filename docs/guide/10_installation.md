# 10 — Installation (Linux & Windows) + PATH

Cette page décrit **l'installation locale** de BlockBus depuis le dépôt (source),
et la mise à disposition de la commande `blockbus` dans le **PATH** utilisateur.

> BlockBus est packagé comme un package Python standard (`pyproject.toml`) :
> - installation via `pip` (user / venv)
> - ou via `pipx` (recommandé pour un CLI global isolé)

## Prérequis

- Python **≥ 3.10**
- Git (optionnel, uniquement si vous utilisez `--clone`)
- Sur Linux : `bash`
- Sur Windows : PowerShell

## Méthode recommandée : pipx (Linux)

`pipx` installe le CLI dans un environnement isolé et gère le PATH.

```bash
# installer pipx (si nécessaire)
python3 -m pip install --user -U pipx
python3 -m pipx ensurepath

# installer BlockBus depuis le dépôt local
pipx install . --force

# vérifier
blockbus --help
```

## Installation utilisateur : pip --user (Linux)

```bash
python3 -m pip install --user -U .
blockbus --help
```

### PATH sur Linux (si `blockbus` n'est pas trouvé)

Les scripts `pip --user` sont généralement dans :

- `$(python3 -m site --user-base)/bin`

Ajoutez ce dossier à votre PATH (ex : via `~/.profile`) :

```bash
export PATH="$(python3 -m site --user-base)/bin:$PATH"
```

## Script d'installation Linux (gère PATH)

Le dépôt contient un script prêt à l'emploi :

- Linux : [`scripts/install_linux.sh`](../../scripts/install_linux.sh)
- Windows : [`scripts/install_windows.ps1`](../../scripts/install_windows.ps1)

```bash
./scripts/install_linux.sh
```

Options utiles :

```bash
./scripts/install_linux.sh --pipx
./scripts/install_linux.sh --no-path
./scripts/install_linux.sh --clone <GIT_URL> --clone-dir ~/.local/share/blockbus-src
```

## Windows (PowerShell)

### Installer depuis le dépôt local

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1
blockbus --help
```

### Ajouter au PATH (User)

Par défaut, le script ajoute le dossier `Scripts` de l'installation user au PATH (User).
Il faut **redémarrer le terminal**.

Pour éviter toute modification de PATH :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1 -NoPath
```

## Initialiser un projet n'importe où (CLI)

Une fois `blockbus` disponible :

```bash
blockbus init . --name my_project --venv --git
```

- `--venv` : crée un `.venv` (Python standard)
- `--git` : `git init`
- `--ui` : crée un dossier `ui/` (facultatif, n'affecte pas le runtime)

## Installation dans un venv (par projet)

Si vous préférez installer BlockBus **dans** le venv :

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -U .
blockbus --help
```

Sur Windows (PowerShell) :

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install -U .
blockbus --help
```
