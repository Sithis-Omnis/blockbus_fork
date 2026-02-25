# Pack: blockbus-http (capability network)

`blockbus-http` is an **official** BlockBus pack that provides SSRF-resistant HTTP tools.

It is a **pack** (not a builtin) on purpose:
- network access is a *capability* that should be explicitly installed/allowed
- provenance can explain *which dist* introduced network tooling
- projects can enforce policies later (caps, allowlists, budgets)

## Install

Editable install from the repo:

```bash
pip install -e packs/blockbus-http
```

Then (depending on your allow/lock configuration) enable the dist in your project so entrypoints are loaded.

## Security model (fail-closed by default)

### Default policy

- Allowed schemes: `http`, `https`
- Denied by default (SSRF protection):
  - `localhost` / loopback (`127.0.0.1`, `::1`)
  - private IP ranges (RFC1918 / IPv6 ULA)
  - link-local (`169.254.0.0/16`, IPv6 link-local)
  - non-global / special ranges (multicast, reserved, unspecified)
- If DNS resolution fails, the request is denied (fail-closed).

### Opt-in overrides (tool profile state)

You can opt in **explicitly** via a tool profile state merged by `tools.call`:

```toml
[tools.profiles.http_local]
tool = "http.request"

[tools.profiles.http_local.state]
allow_localhost = true
allow_private_ips = false
allowed_schemes = ["http", "https"]
max_bytes = 500000
default_timeout_sec = 10
```

⚠️ Allowing localhost/private ranges can enable SSRF-style access to internal services. Do this only when you control the environment.

## Tools

### `http.request`

Low-level request tool.

Inputs (subset):
- `method`: GET/POST/PUT/PATCH/DELETE/HEAD
- `url`
- `headers`, `params`
- `json`: JSON body
- `data`: raw body (utf-8 if string)
- `timeout_sec`, `max_bytes`
- `allow_redirects` (default false)
- policy keys: `allow_localhost`, `allow_private_ips`, `allowed_hosts`, `allowed_schemes`

Output:
- `{ok,status,url,headers,text,bytes,content_type,json,truncated,error,elapsed_ms}`

### `http.get_json`

Convenience wrapper: GET + parse JSON.

Output:
- `{ok,value,status,error}`

### `http.head`

HEAD request returning status + headers.

Output:
- `{ok,status,headers,error}`

## Examples

### 1) GET JSON → output.json

```yaml
- op: tools.call
  params:
    name: http.get_json
    args:
      url: "https://example.com/data.json"
- op: transduce.extract
  params:
    path: "result.value"   # tool.result/v1 wrapper structure
    as: "data.json/v1"
    set_primary: true
- op: output.json
  params:
    select: primary
    overwrite: true
```

### 2) Batch multiple HEAD requests

```yaml
- op: tools.batch
  params:
    calls:
      - { id: a, name: http.head, args: { url: "https://example.com" } }
      - { id: b, name: http.head, args: { url: "https://example.org" } }
    aggregate: true
    set_primary: aggregate
- op: output.json
  params: { select: primary, overwrite: true }
```

### 3) Extract a field from JSON

```yaml
- op: tools.call
  params:
    name: http.request
    args:
      url: "https://api.example.com/items"
      headers: { Accept: "application/json" }
- op: transduce.extract
  params:
    path: "result.json.items[0].title"
    as: "data.text/v1"
    set_primary: true
- op: output.text
  params: { select: primary, overwrite: true }
```
