# Circuit DSL (YAML)

A circuit is a list of `steps`. Each step is a dict with **one operator**.

Optional top-level keys:

- `uses:` list of Python modules to import before execution (operator plugins)

```yaml
version: 1
uses:
  - myproj.ops_bio
steps:
  - bio.brain.simulate: {n: 42}
```

Key concept: **multi-input / multi-output wiring**
- `in:` collects inputs (literals, `$path` refs, or templates).
- `out:` routes outputs to one or more env paths.

## Example: chat with memory

```yaml
version: 1
steps:
  - input.normalize: {}

  - memory.search:
      in:
        scope: "private:chat"
        query: "$input.text"
        k: 8
      out:
        text: memory.context

  - llm.prompt:
      template_file: prompts/chat.prompt
      out:
        text: output.text

  # Alternative: chat-style call
  - llm.chat:
      messages:
        - {role: system, content: "Tu es concis."}
        - {role: user, content: "{{input.text}}"}
      out:
        text: output.text

  - output.text: {}
```

## Control flow

### if
```yaml
- flow.if:
    cond: "input.type == 'json'"
    then: [...]
    else: [...]
```

### while / until
```yaml
- flow.until:
    cond: "vars.ok == true"
    max_iter: 3
    do: [...]
```

### foreach
```yaml
- flow.foreach:
    over: "$vars.items"
    as: "item"
    do: [...]
```

### parallel
```yaml
- flow.parallel:
    mode: threads   # sequential|threads (accepted, but executed deterministically in core)
    max_workers: 4
    branches:
      recall:
        steps: [...]
        export:
          memory.context: memory.recall
      draft:
        steps: [...]
        export:
          llm.text: vars.draft
```

Branch results are stored under `vars.parallel.<branch>`. If `export` is provided,
those values are merged back into the parent env at commit time.

Note: core execution is deterministic: branches are run sequentially with isolated env snapshots.
If `mode: threads` is requested, a warning event is emitted but execution remains sequential.

### fan-in (explicit merge)

```yaml
- flow.fanin:
    from: vars.parallel
    select:
      - branch: recall
        path: memory.context
        into: memory.recall
      - branch: draft
        path: llm.text
        into: vars.draft
    into: vars.fanin_summary
```

## Custom operators (plugins)

Create a module in your project (example: `myproj/ops_bio.py`):

```python
from blockbus.ops import op

@op('bio.brain.simulate')
def simulate(params, env, ctx):
    n = int(params.get('n', 10))
    return {"result": {"neurons": n}, "text": f"simulated {n} neurons"}
```

Then import it from YAML:

```yaml
version: 1
uses:
  - myproj.ops_bio
steps:
  - bio.brain.simulate:
      n: 42
      out:
        json: vars.brain
        text: vars.note
```
