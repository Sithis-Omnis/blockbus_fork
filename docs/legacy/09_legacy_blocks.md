# 02 — Blocks & Stack

## Ce que c’est

- Un **Block** : une fonction (ctx, messages) -> messages
- Un **Stack** : une liste ordonnée de blocks

Ça permet à un utilisateur peu technique d’enchaîner des briques simples, tout en
laissant la liberté d’un code Python classique.

## Exemple : ajouter mémoire + prompt

```python
from blockbus import Project, blocks as b

project = Project.load(".")
s = (
    project.stack()
    .then(b.memory.search(collection="project", scope="private", k=5))
    .then(b.prompt.llm("Mémoire:\n{{memory}}\n\nQ: {{input}}\nA:"))
    .then(b.output.text())
)

print(s("Que fait la mémoire dans Cogstack ?"))
```

## Les namespaces

- `blocks.prompt.llm(template)`
- `blocks.memory.search(...)` / `blocks.memory.add(...)`
- `blocks.tools.call(name, args=...)`
- `blocks.guards.json_parse()` (utile pour contrôler des sorties)
- `blocks.output.text()`

