# Quickstart local LLM (Ollama + LM Studio)

Ce guide vise le « chemin heureux » : **projet → LLM local → UI → run**.

## 1) Ollama (recommandé)

### Installer / démarrer Ollama

- Installe Ollama (Windows/macOS/Linux) puis démarre le service.
- Vérifie que le serveur répond sur `http://localhost:11434`.

### Créer un projet BlockBus

```bash
blockbus init . --provider ollama --model llama3.1:8b
```

### Tester le profil LLM

```bash
blockbus llm test --path .
```

### Ouvrir l’UI (sans npm)

```bash
blockbus up
```

### Exécuter depuis l’UI (dev)

`blockbus up` expose l’UI **et** l’API dev sur le même port (pas besoin de Node/NPM).

Dans l’UI : onglet **Run**, coche **DEV**, puis **Run now**.

---

## 2) LM Studio (serveur local OpenAI-compatible)

### Activer le serveur LM Studio

Dans LM Studio :
- Charge un modèle.
- Active le serveur local **OpenAI compatible** (l’URL par défaut est en général `http://localhost:1234/v1`).

### Créer un projet BlockBus

```bash
blockbus init . --provider lmstudio --model <nom_du_modele>
```

Notes :
- `provider=lmstudio` est un preset BlockBus (alias OpenAI-compatible), avec `base_url` par défaut `http://localhost:1234/v1`.
- `api_key_env` peut rester vide ou être un dummy pour les serveurs locaux.

### Tester le profil LLM

```bash
blockbus llm test --path .
```

---

## 3) Export + run hors UI

Export `graph.json` depuis l’UI (onglet workflow), puis :

```bash
blockbus graph run --path . --graph graph.json --export
```

Artefacts :
- `runs/<run_id>/graph.json`
- `runs/<run_id>/state.json`
- `runs/<run_id>/events.ndjson`
