# 12 — Adapters (OpenAI, OpenAI-compatible, Ollama, LM Studio)

BlockBus sépare le backend LLM via une interface légère (`LLMAdapter`).

Dans le code, c’est un **Protocol** (duck-typing) :

```python
from typing import Protocol, Dict, Any

class LLMAdapter(Protocol):
    def complete(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        ...

    # optionnel
    def chat(self, messages: list[dict], *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        ...
```

## OpenAI

Installer :

```bash
pip install "blockbus[openai]"
export OPENAI_API_KEY="..."
```

Utiliser :

```python
from blockbus.adapters import OpenAIAdapter
llm = OpenAIAdapter(model="gpt-4.1-mini")
```

## Endpoints OpenAI-compatible (vLLM, LM Studio, etc.)

Quand tu as un endpoint compatible `/v1` (style OpenAI), utilise :

```python
from blockbus.adapters import OpenAICompatibleAdapter
llm = OpenAICompatibleAdapter(base_url="http://localhost:1234/v1", api_key="unused", model="...")
```

## Ollama

Deux modes :
- **natif** (`http://localhost:11434`) via `OllamaAdapter`
- **OpenAI-compatible** (`http://localhost:11434/v1`) via `OpenAICompatibleAdapter`

```python
from blockbus.adapters import OllamaAdapter
llm = OllamaAdapter(model="llama3.1", base_url="http://localhost:11434")
```

## LM Studio

LM Studio expose généralement un endpoint OpenAI-compatible sur `http://localhost:1234/v1`.
BlockBus fournit un adapter de confort :

```python
from blockbus.adapters import LMStudioAdapter
llm = LMStudioAdapter(model="...", base_url="http://localhost:1234/v1", api_key="unused")
```

## Intégration via `blockbus.toml` (Project)

Dans un projet, `Project._make_llm()` supporte :

```toml
[llm]
provider = "openai" | "ollama" | "lmstudio" | "openai_compat" | "none"
model = "gpt-4.1-mini"
base_url = "..."   # selon provider
api_key_env = "OPENAI_API_KEY"
```

## Notes sur la sérialisation Message M

Si tu construis des payloads structurés, BlockBus utilise l’alias JSON canonique `schema`.
En Python, la propriété interne est `schema_uri`.

Ex (JSON export) :

```json
{"schema": "llm.output/v1", "text": "..."}
```
