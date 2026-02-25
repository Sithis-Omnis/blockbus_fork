# Demo project (agent-style patterns)

This folder is a **copy/paste-able** project skeleton to show “agent-like” usage.

## Option A — OpenAI

```bash
blockbus init myproj --provider openai --model gpt-4.1-mini
cd myproj
blockbus secrets set OPENAI_API_KEY
blockbus run --circuit circuits/agent_chat.yaml --input "Bonjour"
```

## Option B — Ollama / LMStudio (OpenAI-compatible)

```bash
blockbus init myproj --provider ollama --model llama3.1
# or: --provider lmstudio --base-url http://localhost:1234/v1
cd myproj
blockbus run --circuit circuits/agent_chat.yaml --input "Hello"
```

## Files

- `circuits/agent_chat.yaml` — memory + system prompt + user prompt → `llm.chat` → store to memory
- `circuits/reflexive_loop.yaml` — a tiny “reflect then answer” 2-pass pattern
- `prompts/` — prompt parts used by `prompt.compose`
