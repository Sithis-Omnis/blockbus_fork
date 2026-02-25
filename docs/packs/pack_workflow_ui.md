# Pack Workflow for Interactive UI (Studio)

This document describes the workflow for using plugin packs with the BlockBus Studio (UI).

## Workflow Steps

### 1. Install the Pack
Install the pack in the Python environment where BlockBus is running. If you are developing the pack, use an editable install:
```bash
pip install -e /path/to/my-pack
```

### 2. Enable the Pack
Packs are disabled by default for security. Enable the pack for your project:
```bash
blockbus packs enable my-dist-name
```
Verify it is enabled:
```bash
blockbus packs list
```

### 3. Start or Restart the Dev API
The UI communicates with your project via the Dev API. If it's already running, restart it to pick up the new entry points:
```bash
blockbus ui dev-api --allow-run
```
*Note: `blockbus up` starts both the UI and the Dev API in one command.*

### 4. Refresh the UI Packs View
In the BlockBus Studio:
1. Go to the **Packs** view.
2. Click **⟳ Refresh**.
3. Verify that your pack appears as **enabled**.

### 5. Verify Provenance in Catalog
1. Go to the **Workflow** or **Nodes** view.
2. Open the **Operator Palette** or **Catalog**.
3. Locate the operators or tools provided by your pack.
4. Verify that their **provenance** (displayed in the metadata/details) correctly identifies your pack as the origin.

## Troubleshooting
- **Pack not listed**: Ensure the pack is installed (`pip list`) and has the correct entry points (`blockbus packs list`).
- **Pack disabled**: Check your `blockbus.toml`'s `plugins.allow` section.
- **UI not updating**: Ensure the Dev API is running and reachable from your browser.
