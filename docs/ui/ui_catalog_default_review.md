# ui_catalog.default.json — revue (v18)

Généré depuis le code BlockBus. Ops: **15**.

## Blocs inclus (par catégorie)

### Core

- **Normalize input** (`input.normalize`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Output text** (`output.text`) — inputs_schema: yes; in_ports: in; out_ports: -

### Guards

- **Parse JSON** (`guards.json_parse`) — inputs_schema: yes; in_ports: in; out_ports: -

### LLM

- **LLM Chat** (`llm.chat`) — inputs_schema: yes; in_ports: in; out_ports: out
- **LLM Prompt** (`llm.prompt`) — inputs_schema: yes; in_ports: -; out_ports: out

### Memory

- **Memory add** (`memory.add`) — inputs_schema: yes; in_ports: in; out_ports: -
- **Memory embed add** (`memory.embed_add`) — inputs_schema: yes; in_ports: in; out_ports: -
- **Memory embed search** (`memory.embed_search`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Memory hybrid search** (`memory.hybrid_search`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Memory search** (`memory.search`) — inputs_schema: yes; in_ports: -; out_ports: -

### Prompt/files

- **Prompt compose** (`prompt.compose`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Prompt edit** (`prompt.edit`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Prompt load** (`prompt.load`) — inputs_schema: yes; in_ports: -; out_ports: -
- **Prompt save** (`prompt.save`) — inputs_schema: yes; in_ports: -; out_ports: -

### Tools

- **Call tool** (`tools.call`) — inputs_schema: yes; in_ports: -; out_ports: out, out.result

## Connexions typiques (patterns)

Ces connexions sont principalement **state-based** (via `in/out` + dotted paths dans l’état), pas un câblage strictement typé par ports.

### Chat classique (pattern de base)

`input.normalize` → `memory.search` → `llm.prompt` → `memory.add` → `output.text`

### Prompt-file (édition/sauvegarde)

`prompt.load` → `prompt.edit` → `prompt.save`

### Mémoire sémantique (vector)

`memory.embed_add` → `memory.embed_search`

### Hybrid search + chat

`memory.hybrid_search` → `llm.chat`

### Guard JSON avant tool / LLM

`guards.json_parse` → (`tools.call` ou `llm.chat`)

## Limites actuelles (important pour l’UI)

Dans ce catalog, seuls **`llm.*`** et **`tools.call`** déclarent des `out_ports` structurés (`llm.output/v1`, `tool.result/v1`). Quelques built-ins (ex: `memory.add`, `guards.json_parse`, `output.text`) déclarent maintenant des `in_ports`, ce qui permet à l’UI d’auto-ajouter une gate **`port_contract`** sur certaines edges. Cela ne remplace pas (encore) un câblage strictement typé, mais ajoute un garde-fou utile.

## Recommandation itération suivante

Compléter `OpSpec.in_ports/out_ports` pour davantage de built-ins (ex: `memory.search`, `prompt.*`, etc.), puis ajouter côté UI un mode **auto-connect** (suggestion d’edges + auto-gate `port_contract`) basé sur ces ports.
