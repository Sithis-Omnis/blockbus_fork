# Tool Profiles v1 (project config)

Tool profiles are **project-defined instances** of tools.

They exist to centralize configuration ("state", secrets mappings, provider
choices) while keeping graphs portable.

Profiles are *not* tools and *not* ops. They are named configs that
`tools.call` can resolve.

## 1) TOML format

In `blockbus.toml`:

```toml
[tools.profiles.web_search_default]
tool = "web.search"
state = { provider = "serpapi", region = "fr", timeout_sec = 20 }
```

Keys:
- `tool` (required): tool name resolved by `ToolHub`
- `state` (optional): dict-like config injected as defaults for that profile

Notes:
- v1 keeps secrets out of plain TOML. Use `blockbus secrets` for secret values
  and store only **env mappings** (e.g. `api_key_env="SERPAPI_KEY"`) in `state`
  when required.

## 2) Resolution in `tools.call`

`tools.call` accepts either:

- `{"name": "web.search", "args": {...}}`
- `{"profile": "web_search_default", "args": {...}}`

Resolution rules:

1. If `profile` is present, resolve `profile → tool` using `Project.tool_profiles`.
2. Merge inputs (lowest → highest priority):
   - ToolSpec `state.defaults` (if used by the tool)
   - Profile `state` (from `blockbus.toml`)
   - Node `args` (graph/UI)

The merged dict becomes the tool call args.

## 3) Editing profiles

Profiles can be edited via:

### 3.1 File
Edit `blockbus.toml` directly.

### 3.2 CLI (generic, v1)
Use the config editor:

```bash
blockbus config get tools.profiles.web_search_default
blockbus config set tools.profiles.web_search_default.state.timeout_sec 30
```

### 3.3 UI (optional)
The optional UI exposes a **Project → Tools profiles** section.

Recommended safety behavior:
- require explicit confirmation (arm checkbox) before applying edits
- show a diff preview of changes (future)

## 4) Interaction with MessageBundle & ports

Profiles do not change the message model.

They only influence the args sent to the tool and therefore which typed outputs
`tools.call` can publish (e.g. JSON parsing settings, provider choice).
