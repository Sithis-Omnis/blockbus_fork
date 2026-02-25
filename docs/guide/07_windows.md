# 07 — Compatibilité Linux/Windows & installation modulaire

## Cross-platform

- Le cœur est **stdlib-only** autant que possible (sqlite3, argparse, pathlib…)
- La mémoire durable par défaut est **SQLite** (compatible Linux/Windows).
- Les providers LLM sont via adapters (OpenAI, custom).

## Installation modulaire (extras)

- `pip install blockbus` : core minimal
- `pip install "blockbus[openai]"` : provider OpenAI (optionnel)
- `pip install "blockbus[keyring]"` : stocker des secrets via keyring (optionnel)
- `pip install "blockbus[secrets]"` : backend secrets chiffré (optionnel)

> Note : aucune extra `langchain` n’est fournie dans ce dépôt (pour l’instant).

## Conseils pratiques Windows

- Utiliser Python ≥ 3.11
- Préférer un venv par projet
- Garder `blockbus.db` dans le repo mais ignorer le fichier via `.gitignore` si nécessaire


## Installers (scripts)

Voir aussi : [10 — Installation (Linux & Windows)](10_installation.md)

Windows (PowerShell) :

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1
```
