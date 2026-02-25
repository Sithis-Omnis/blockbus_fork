# Profils LLM (plusieurs modèles/endpoints dans un même projet)

Objectif : utiliser plusieurs modèles dans un même workflow, de façon explicite, visible, et **sans répéter les mêmes paramètres sur chaque node**.

Exemples :
- un "router" cheap
- un "writer" plus fort
- un modèle local pour des tâches rapides

BlockBus implémente ça via des **profils** dans `blockbus.toml`.

---

## 1) Config TOML

```toml
[llm]
# profil par défaut si un op llm.* ne précise rien
default_profile = "main"

[llm.profiles.main]
provider = "openai"
model = "gpt-4.1-mini"
api_key_env = "OPENAI_API_KEY"
base_url = ""
temperature = 0.2
max_output_tokens = 800

# (v28-C3) system par défaut (utilisé par llm.chat *en mode convenience*)
# Injecté seulement si tu n'as pas fourni messages[] ni system/developer/machine dans le node.
system = """You are a helpful assistant."""

# (v28-C3) json_mode par défaut (utilisé si params.json_mode est absent)
json_mode_default = false

[llm.profiles.router]
provider = "ollama"
model = "qwen2.5:7b"
base_url = "http://localhost:11434"
temperature = 0.0
max_output_tokens = 200

[llm.profiles.writer]
provider = "openai"
model = "gpt-4.1"
temperature = 0.2
max_output_tokens = 1200
```

### Variante : charger system depuis un fichier

```toml
[llm.profiles.main]
# ...
system_file = "prompts/system_main.txt"
```

BlockBus résout `system_file` au chargement du projet.

---

## 2) Utiliser un profil dans un circuit

### Régime 1 (YAML)

```yaml
- llm.chat:
    profile: "router"
    # ici on override system explicitement (le profil.system ne s'applique pas)
    system: "Classifie la requête..."
    user: "$input.text"
    out:
      text: vars.route

- llm.prompt:
    profile: "writer"
    template_file: prompts/chat.prompt
    out:
      text: output.text
```

### Régime 2 (Builder)

Tu passes le même paramètre `profile` dans `params`.

---

## 3) Règle exacte : quand `profile.system` est utilisé ?

Dans `llm.chat` :

- Si `messages` est fourni (ou `from_env` qui contient `messages`) : **aucune injection**.
- Sinon (mode "convenience") :
  - si le node **ne fournit pas** `system/developer/machine` : `profile.system` est injecté (s’il est non vide).
  - si le node fournit un de ces champs : le node gagne.

Dans `llm.prompt` :

- pas de notion native de system (c'est une génération de prompt/completion).

---

## 4) UI : préremplissage + reset vers defaults

En mode simple, l’UI peut :

- préremplir `profile`, `temperature`, `max_tokens`, `json_mode`, `system` depuis le projet.
- proposer un bouton “Reset overrides” (supprime les champs explicitement définis, et laisse l’héritage profil/projet faire le boulot).

---

## 5) CLI : tester un profil

```bash
blockbus llm test --profile main
blockbus llm test --profile router
```

