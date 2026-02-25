# ToolSpec v1 (Message-M native)

Tools are external capabilities (scripts, APIs, libraries). They are NOT ops.
BlockBus calls tools via the single built-in op: `tools.call`.

Tool metadata is expressed as **Message M (structured)** so it can be indexed,
validated, and transported like everything else.

## 1) ToolSpec as Message M

Tool specs use:
- `payload.kind = "structured"`
- `payload.schema_uri = "tool.spec/v1"`

The structured payload is a JSON object:

```json
{
  "name": "web.fetch",
  "summary": "Fetch a webpage",
  "classes": ["webtools", "osint"],

  "inputs": {
    "mode": "hybrid",
    "json_schema": {"type": "object", "properties": {"url": {"type":"string"}}, "required": ["url"]},
    "python": {
      "callable": "tools.web:fetch",
      "signature": "fetch(url: str, timeout_sec: int = 20) -> dict"
    }
  },

  "outputs": [
    {"name": "out", "kinds": ["structured"], "schemas": ["web.page/v1"], "json_string": false}
  ],

  "state": {
    "json_schema": {"type":"object", "properties": {"timeout_sec": {"type":"integer"}}},
    "defaults": {"timeout_sec": 20},
    "requires_env": ["HTTP_PROXY"],
    "env_map": {"api_key": "SERPAPI_KEY"}
  }
}
```

Notes:
- `classes` are tags. A tool may belong to multiple classes.
- `inputs` support **Python type hints** and/or **JSON Schema**.
- `outputs[*].kinds/schemas` reuse the vocabulary of `port_contract`.

## 2) Tool Profiles (project config)

See also: `docs/spec/tool_profiles_v1.md`.

Tools are often used via project-defined profiles (instances):

```toml
[tools.profiles.web_search_default]
tool = "web.search"
state = { provider = "serpapi", region = "fr", timeout_sec = 20 }
secrets = { api_key_env = "SERPAPI_KEY" }
```

Profiles let users configure state/env in one place (file, CLI, UI), while
keeping graphs portable.

## 3) Invocation (`tools.call`) output model

`tools.call` publishes a **MessageBundle**:

- channel `out.result`: always publish a stable wrapper `tool.result/v1`
- channel `out`: when possible, publish a typed output message using the tool's
  declared `outputs` (e.g. parse JSON string deterministically)
- channel `out.<name>`: additional named outputs (when declared)

The primary message (`_bb.last_message`) should be the typed output when
available, otherwise the wrapper.

This allows downstream contracts using existing gates:
- `message/schema` on the typed output schema
- `port_contract` on edge ports

## 4) UI catalog export

UI catalogs MAY include ToolSpecs alongside OpSpecs so the UI can:

- list available tools
- filter tools by `classes`
- generate parameter forms from `inputs.json_schema`
- render dynamic output handles for `tools.call` (`out`, `out.result`, `out.<name>`)

## 5) Installation & classes

Tool packs may be installed via a future CLI:

`blockbus install webtools`

Where `webtools` resolves to a package that provides ToolSpecs + tools providers.
