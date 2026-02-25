# BlockBus Pack Developer Guide

This guide describes how to create, register, and use a new pack in the BlockBus ecosystem.

## 1. Pack Structure
A pack is a standard Python distribution (setuptools/hatch/poetry).

### Required Entrypoints
Entry points are used for discovery. Add them to your `pyproject.toml`:

```toml
[project.entry-points."blockbus.pack"]
my_pack = "my_pkg.manifest:get_manifest"

[project.entry-points."blockbus.ops"]
my_ops = "my_pkg.ops:register_ops"

[project.entry-points."blockbus.tools"]
my_tools = "my_pkg.tools:register_tools"
```

### Manifest Format
The blockbus.pack entry point should point to a callable that returns a dictionary matching the `PackManifest` schema (`src/blockbus/packs/manifest.py`):

```python
def get_manifest():
    return {
        "package": "my-dist-name",
        "version": "0.1.0",
        "summary": "Short description of the pack.",
        "capabilities": ["network", "filesystem"],
        "aliases": ["my", "shortcut"],
        "provides": {"ops": True, "tools": True}
    }
```

## 2. Component Registration
### Operators (blockbus.ops)
The entry point points to a callable that receives the `OperatorRegistry`.

```python
def register_ops(registry):
    @registry.op("my.op.name")
    def my_op(params, state, ctx):
        return {"result": "ok"}
```

### Tools (blockbus.tools)
The entry point points to a callable that receives the `ToolRegistry`.

```python
def register_tools(registry):
    registry.register("my_tool", my_tool_fn)
```

## 3. Allowlist and Lockfile Interaction
- **Install**: Use `pip install -e .` for local development.
- **Identify**: Verify your canonical dist name with `blockbus packs list`.
- **Enable**: Add your dist name or pack ID to `plugins.allow` in `blockbus.toml`.
- **Lock**: Update your lockfile with `blockbus packs lock freeze`.
- **Verify**: Run `blockbus packs verify` to ensure the environment matches the lock.

## 4. UI / Studio Workflow
- **Load**: The Studio (`blockbus up`) loads discovered and enabled packs from the local Python environment.
- **Refresh**: Use the **⟳ Refresh** button in the **Packs** view to reload from the Dev API (`blockbus ui dev-api`).
- **Provenance**: Catalog items will show your pack's distribution name as their origin.
- **Rebuilding the UI**:
  - If you need to change the UI itself (React code in `ui/`):
    - Run `npm install && npm run build` in the `ui/` folder.
    - Built assets are in `ui/dist/`.
    - Copy them to `src/blockbus/ui/static/`.
    - Run `blockbus up` to serve the updated UI.
