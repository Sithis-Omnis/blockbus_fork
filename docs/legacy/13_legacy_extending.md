# 06 — Étendre Cogstack (Blocks, Tools, prompts utilisateurs)

## A) Créer un Block en 10 lignes

```python
from blockbus.blocks import block

@block("my.uppercase")
def uppercase(ctx, messages):
    from blockbus.stack import extract_text
    txt = extract_text(messages[-1]) or ""
    return [messages[-1].text(txt.upper())]  # ou Message.text(...)
```

## B) Prompts “utilisateur” comme module

La manière la plus simple : écrire un block qui encapsule un template.

```python
from blockbus.blocks import block
from blockbus.schemas.core import LlmPromptRequestV1
from blockbus.message import Message

@block("prompt.summarize_fr")
def summarize_fr(ctx, messages):
    inp = "..."  # extraire
    req = LlmPromptRequestV1(schema_uri="llm.prompt_request/v1", input=f"Résume: {inp}", model="gpt-4.1-mini")
    out = ctx.llm.generate(req.model_dump(by_alias=True))
    sp = ctx.schemas.parse_structured(out)
    return [Message.structured(sp)]
```

## C) Tools : enregistrer une fonction

```python
from blockbus import Project

p = Project.load(".")
p.tools.register("add", lambda a, b: a + b)

# puis dans un Stack:
# .then(blocks.tools.call("add", args=lambda msgs: {"a": 2, "b": 3}))
```

