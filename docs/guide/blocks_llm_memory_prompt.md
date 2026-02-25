# Blocs Prompt / LLM / Memory (v28-A)

Ce document décrit les **ops** (blocs) concernés par :
- **Prompt/files** (`prompt.*`)
- **LLM** (`llm.*`)
- **Mémoire** (`memory.*`)

Et ajoute les blocs d’entrée / inspection utilisés dans les templates UI :
- `input.user_text`
- `debug.tap`

> Rappel : BlockBus est un orchestrateur. Les ops lisent/écrivent le **state** (`env`) et tracent des **Messages M** typés. Les gates font des **contrats**, pas de la magie.

---

## Convention `out:` (bindings)

La plupart des ops retournent un dictionnaire (ex: `{"text": "..."}`).

Dans un circuit, tu peux écrire :

```yaml
- llm.chat:
    system: "Tu es concis."
    user: "$input.text"
    out:
      text: output.text
```

`out` signifie : **copier la clé `text` du retour** dans `env.output.text`.

Dans l’UI v28-A, les `out bindings` sont éditables **par node** (param d’op, pas une gate).

---

## Entrée

### `input.user_text`

**But** : définir explicitement un prompt utilisateur *dans le graph* (chemin heureux no‑code).

**Params**
- `text` (string) — prompt (alias `prompt`)

**Effets state**
- écrit `env.input.text = text`
- appelle la normalisation (`normalize_input(env)`), ce qui met à jour :
  - `env.input.type` ∈ `json|bool|int|float|text`
  - `env.input.value` (valeur parsée)
  - `env.input.json` (si JSON)

**Trace**
- émet un Message M primaire `data.text/v1` sur le port `out`.

### `input.normalize`

**But** : normaliser `env.input.text` en `input.type/value/json` (op « normalizer » pure).

**Params** : aucun.

**Effets state**
- lit `env.input.text` (string)
- met à jour `env.input.type/value/json`.

---

## Prompt / files

### `prompt.load`

**But** : charger un fichier texte et le tracer comme `data.text/v1`.

**Params**
- `path` (string) — chemin relatif au projet (alias `file`, `template_file`)

**Effets state**
- ne modifie pas automatiquement `output.text` (utilise `out:` si tu veux copier)

**Retour**
- `{"text": <contenu>}`

**Trace**
- Message M primaire `data.text/v1` sur `out`.

### `prompt.save`

**But** : sauvegarder du texte dans un fichier.

**Params**
- `path` (string) — chemin (alias `file`)
- `text` (string, optionnel)
- `from_env` (string, optionnel) — dotted path source (alias `source`) si `text` absent

**Effets state**
- écrit le fichier.

**Retour**
- `{"ok": true}`

### `prompt.compose`

**But** : composer du texte à partir de morceaux (templates + env + fichiers).

**Params**
- `parts` (list)
  - string : template `{{path}}`
  - `{env: "a.b.c"}` : lit `env[a][b][c]`
  - `{text: "..."}` : template
  - `{file: "prompts/x.txt"}` : lit un fichier
- `joiner` (string, default `""`)
- `save_to` (string, optionnel) — écrit aussi dans ce fichier

**Retour**
- `{"text": <texte_composé>}`

**Trace**
- Message M primaire `data.text/v1` sur `out`.

### `prompt.edit`

**But** : éditer un texte via LLM (petit « editor »).

**Params**
- `from_env` (string) — source text path (alias `source`)
- `text` (string, optionnel) — si présent, remplace `from_env`
- `instruction` (string) — consigne d’édition
- `profile` (string, optionnel) — profil LLM
- `max_tokens` (int, optionnel)
- `temperature` (float, optionnel)

**Effets state**
- écrit `env.llm.prompt` (prompt envoyé) et `env.llm.text` (résultat)

**Retour**
- `{"text": <texte>, "prompt": <prompt>}`

**Trace**
- Message M primaire `llm.output/v1`.

---

## LLM

### `llm.prompt`

**But** : appel LLM « completion » (un seul prompt string).

**Params**
- `template` (string) — template `{{path}}`
- `template_file` (string) — lit un fichier et l’utilise comme template
- `from_env` (string) — lit le prompt depuis un dotted path
- `profile` (string, optionnel)
- `max_tokens` (int, optionnel)
- `temperature` (float, optionnel)
- `json_mode` (bool, default false)

**Effets state**
- `env.llm.prompt`
- `env.llm.text`
- `env.llm.profile` (si `profile` fourni)

**Retour**
- `{"text": <réponse>, "prompt": <prompt>}`

**Trace**
- Message M primaire `llm.output/v1`.

### `llm.chat`

**But** : appel LLM chat (liste de messages).

**Params** (deux styles)

1) **messages explicites**
- `messages`: `[{role, content}, ...]`
- `from_env`: dotted path vers une liste `messages`

2) **convenience prompts**
- `system` / `system_prompt`
- `machine` / `machine_prompt` (alias system)
- `developer` / `developer_prompt` (traité comme system pour compat)
- `user` / `user_prompt` (default: `$input.text`)

Options
- `profile` (string, optionnel)
- `max_tokens` (int, optionnel)
- `temperature` (float, optionnel)
- `json_mode` (bool)

**Effets state**
- `env.llm.messages` (messages résolus)
- `env.llm.text`
- `env.llm.profile` (si `profile`)

**Retour**
- `{"text": <réponse>, "messages": <messages_résolus>}`

**Trace**
- Message M primaire `llm.output/v1`.

---

## Mémoire

### `memory.search`

**But** : recherche mémoire (SQLite, lexical) et injection d’un contexte texte.

**Params**
- `scope` (string, default `private:chat`)
- `query` (string)
- `k` (int, default 5)

**Effets state**
- `env.memory.items` (list)
- `env.memory.context` (string, concaténation des `text`)

**Retour**
- `{"items": [...], "text": <context>}`

**Trace**
- primaire : `memory.op/v1` (op=`search`)
- auxiliaire : `data.text/v1` sur `out.text`.

### `memory.add`

**But** : ajouter un item texte (et/ou data JSON) dans la mémoire.

**Params**
- `scope` (string, default `private:chat`)
- `text` (string, optionnel)
- `json` / `data` (object, optionnel)

**Retour**
- `{"id": <id>}`

**Trace**
- `memory.op/v1` (op=`write`).

### `memory.embed_search`

**But** : recherche vectorielle (mémoire sémantique).

**Pré‑requis**
- `project.embedder` + `project.vector_store` configurés
- sinon l’op lève : `Vector store disabled. Enable [vector].enabled=true in blockbus.toml`

**Params**
- `scope` (string, default `private:chat`)
- `query` (string)
- `k` (int, default 5)

**Effets state**
- `env.memory.embed_items`
- `env.memory.embed_context`

**Retour**
- `{"items": [...], "text": <context>}`

**Trace**
- `memory.embed_op/v1` (op=`embed_search`).

### `memory.embed_add`

**But** : ajouter un item dans la mémoire vectorielle.

**Pré‑requis** : idem `memory.embed_search`.

**Params**
- `scope` (string, default `private:chat`)
- `text` (string)
- `meta` (object, optionnel)

**Retour**
- `{"id": <id>}`

**Trace**
- `memory.embed_op/v1` (op=`embed_add`).

### `memory.hybrid_search`

**But** : combine lexical (SQLite) + vectoriel (si activé).

**Params**
- `scope` (string, default `private:chat`)
- `query` (string)
- `k` (int, default 5)

**Effets state**
- `env.memory.hybrid` (object)

**Retour**
- `{"lexical": [...], "semantic": [...], "text": <context>}`

**Trace**
- `memory.embed_op/v1` (op=`hybrid_search`).

---

## Inspection

### `debug.tap`

**But** : inspection intercalable **sans casser le flux**.

L’op enregistre un « tap » (label + extrait) et émet un event `debug.tap`.

**Params**
- `label` (string)
- `select` (string)
  - `primary` (défaut)
  - `port:<name>` (ex: `port:out.result`)
  - `schema:<uri>` (ex: `schema:llm.output/v1`)
  - `env:<dotted>` (ex: `env:llm.messages`)
- `show` (string)
  - `text`
  - `wire`
  - `payload.<path>` (ex: `payload.text`)

**Effets state**
- `env.debug.last_tap`
- `env.debug.taps[]` (append)

**Events**
- `debug.tap` (inclut `label`, `select`, `show`, `excerpt`).

**Pass‑through**
- `debug.tap` ne change pas le message primaire `_bb.last_message` (ou le restaure).

---

## Template UI (exemples)

Minimal LLM :

```yaml
version: 1
steps:
  - input.user_text:
      text: "Bonjour"  # prompt figé dans le graph (no-code)
  - llm.chat:
      system: "Tu es concis."
      user: "$input.text"
      out:
        text: output.text
  - output.text: {}
```

Chat + mémoire :

```yaml
version: 1
steps:
  - input.user_text:
      text: "Question…"
  - memory.search:
      scope: private:chat
      query: "$input.text"
      k: 5
  - llm.chat:
      system: "Réponds en utilisant le contexte."
      user: "Contexte:\n{{memory.context}}\n\nQuestion:\n{{input.text}}"
      out:
        text: output.text
  - memory.add:
      scope: private:chat
      text: "User: {{input.text}}\nAssistant: {{llm.text}}"
  - output.text: {}
```
