# Pack: blockbus-fs (filesystem capability)

`blockbus-fs` is an **official BlockBus pack** that provides **sandboxed filesystem tools**.

It exists as a *pack* (not a builtin) because filesystem access is a **dangerous capability**. BlockBus core stays compositional; packs declare capabilities explicitly.

## Install

Editable install (dev / repo):
```bash
pip install -e packs/blockbus-fs
```

Then, in your project:
- add the distribution name to your allowlist if you use allow mode (recommended for servers)
- optionally lock/freeze as usual (see `docs/guide/13_packs_plugins_security.md`)

Helpful aliases (builtin registry):
- `fs` -> `blockbus-fs`

So you can also:
```bash
blockbus packs install fs
```

## What it provides

Tools (names stable):
- `fs.read_text(path, encoding="utf-8", max_bytes=1_000_000)`
- `fs.write_text(path, text, encoding="utf-8", overwrite=false)`
- `fs.glob(pattern, max_items=500)`
- `fs.read_json(path, max_bytes=1_000_000)`
- `fs.write_json(path, value, indent=2, overwrite=false)`

All tool outputs are **JSON-serializable**, designed to compose cleanly with:
- `tools.call` / `tools.batch`
- `transduce.extract` (D2)
- `output.json` (D2)
- `debug.tap` (C2/C3)

## Security model (sandbox root)

By default, the sandbox root is the **current working directory** of the BlockBus run.

In practice, when you run `blockbus ...` from your project root (or when the UI runs a project), the CWD is expected to be that project root. This keeps the default safe and predictable.

Rules (default safe):
- absolute paths are **denied**
- path traversal (`..`) is **denied**
- resolved target must be **within sandbox root**
- reads are capped (`max_bytes`), globs are capped (`max_items`)

### Advanced: allow outside root (dangerous)

Each tool accepts:
- `root="..."` (explicit sandbox root)
- `allow_outside_root=true` (**dangerous**, opt-in)

If you use BlockBus in a multi-user setting, you should enforce this via **tool profiles** and a strict allowlist policy (do not expose a UI that lets arbitrary users edit tool args).

## Example circuits

### 1) Read JSON -> extract -> output.text

```yaml
- op: tools.call
  params:
    name: fs.read_json
    args:
      path: data/example.json

- op: transduce.extract
  params:
    path: "result.value.title"
    as: data.text/v1
    default: ""
    set_primary: true

- op: output.text
  params:
    select: primary
    overwrite: true
```

### 2) Batch read multiple files -> output.json

```yaml
- op: tools.batch
  params:
    calls:
      - id: a
        name: fs.read_text
        args: {path: notes/a.txt}
      - id: b
        name: fs.read_text
        args: {path: notes/b.txt}
    aggregate: true
    set_primary: aggregate

- op: output.json
  params:
    select: primary
    overwrite: true
```

## Regime 2 (Python) sketch

```python
from blockbus.project import Project
from blockbus.ir.graph import Graph
from blockbus.dsl.builder import Builder

p = Project.load(".")
b = Builder()

g = Graph()
n1 = b.op("tools.call", params={"name":"fs.read_json", "args": {"path":"data/example.json"}})
n2 = b.op("transduce.extract", params={"path":"result.value", "as":"data.json/v1"})
n3 = b.op("output.json", params={"select":"primary", "overwrite": True})
# ... connect nodes as usual ...
```

(Exact Builder/Graph wiring depends on your circuit style; the important part is: **fs tools are consumed through ToolHub** via `tools.call` / `tools.batch`.)

## Provenance

When installed, the catalog will show:
- `origin.dist = "blockbus-fs"` for the tools provided by this pack (D1).
