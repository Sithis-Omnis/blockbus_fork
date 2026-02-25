# Prompts

A `.prompt` file is just **plain text** (same as `.txt`).
It can contain `{{placeholders}}` that are replaced from the environment.

Example `prompts/chat.prompt`:

```text
Mémoire:
{{memory.context}}

Utilisateur:
{{input.text}}

Assistant:
```

Circuit step:

```yaml
- llm.prompt:
    template_file: prompts/chat.prompt
```

You can also inline:

```yaml
- llm.prompt:
    template: "Question: {{input.text}}\nRéponse:"
```

## prompt.compose (superblock)

Compose a prompt from parts, then call the LLM using `from_env`:

```yaml
- prompt.compose:
    parts:
      - {file: prompts/chat.prompt}
      - {text: "\n(Contrainte) Réponds de façon structurée."}
    out: { text: vars.prompt }

- llm.prompt:
    from_env: vars.prompt
    out: { text: output.text }
```

## prompt.edit

Non-interactive edit:

```yaml
- prompt.edit:
    file: prompts/chat.prompt
    replacements:
      - {find: "Assistant:", replace: "Assistant (réponse courte):"}
    save_to: prompts/chat.prompt
```
