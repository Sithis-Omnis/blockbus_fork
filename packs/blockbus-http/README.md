# blockbus-http

An official BlockBus pack providing **sandboxed HTTP tools** with SSRF-resistant defaults.

## Install (editable)

```bash
pip install -e packs/blockbus-http
```

## Tools

- `http.request`
- `http.get_json`
- `http.head`

By default, requests are limited to `http/https`, **deny localhost and private IPs**, and cap response size.

See `docs/guide/22_pack_blockbus_http.md` in the main BlockBus repo for details and examples.
