from __future__ import annotations

"""HTTP tools for BlockBus (SSRF-resistant by default).

Security properties
-------------------
- Only http/https schemes by default.
- Denies localhost/loopback and private IP ranges by default (SSRF protection).
- Best-effort DNS resolution; denies if host cannot be resolved (fail-closed).
- Response bodies are capped by max_bytes.
- Tools never throw: they return {ok:false, error:{code,message}}.

Tool profile state keys (merged into args by tools.call)
-------------------------------------------------------
- allow_localhost: bool (default False)
- allow_private_ips: bool (default False)
- allowed_hosts: list[str] optional (if set, only these hosts allowed)
- allowed_schemes: list[str] default ["http","https"]
- max_bytes: int default 1_000_000
- default_timeout_sec: float default 20
- verify_tls: bool default True
"""

import json as _json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from ipaddress import ip_address
from typing import Any, Dict, Iterable, Optional, Union


JsonValue = Union[None, bool, int, float, str, list["JsonValue"], dict[str, "JsonValue"]]


def _is_json_compat(v: Any, *, max_depth: int = 50) -> bool:
    if max_depth <= 0:
        return False
    if v is None or isinstance(v, (bool, int, float, str)):
        return True
    if isinstance(v, list):
        return all(_is_json_compat(x, max_depth=max_depth - 1) for x in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _is_json_compat(val, max_depth=max_depth - 1) for k, val in v.items())
    return False


def _to_json_compat(v: Any) -> JsonValue:
    if _is_json_compat(v):
        return v  # type: ignore[return-value]
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    if isinstance(v, (set, tuple)):
        return [_to_json_compat(x) for x in list(v)]
    return str(v)


def _err(code: str, message: str, **extra: Any) -> Dict[str, Any]:
    e: Dict[str, Any] = {"code": str(code), "message": str(message)}
    for k, v in (extra or {}).items():
        if v is None:
            continue
        e[str(k)] = _to_json_compat(v)
    return {"ok": False, "error": e}


def _norm_host(h: str) -> str:
    return str(h or "").strip().lower()


def _parse_allowed_hosts(v: Any) -> Optional[list[str]]:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return None
        # comma-separated convenience
        return [x.strip().lower() for x in s.split(",") if x.strip()]
    if isinstance(v, list):
        out: list[str] = []
        for x in v:
            if isinstance(x, str) and x.strip():
                out.append(x.strip().lower())
        return out or None
    return None


def _resolve_host_ips(host: str, port: int) -> Union[list[str], Dict[str, Any]]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except Exception as e:
        return _err("dns_failed", "Failed to resolve host.", host=host, detail=str(e))
    ips: list[str] = []
    for fam, _socktype, _proto, _canon, sockaddr in infos:
        try:
            if fam == socket.AF_INET:
                ip = sockaddr[0]
            elif fam == socket.AF_INET6:
                ip = sockaddr[0]
            else:
                continue
            if ip not in ips:
                ips.append(ip)
        except Exception:
            continue
    if not ips:
        return _err("dns_failed", "Failed to resolve host.", host=host)
    return ips


def _ip_is_blocked(ip_str: str, *, allow_localhost: bool, allow_private_ips: bool) -> Optional[Dict[str, Any]]:
    try:
        ip = ip_address(ip_str)
    except Exception:
        return _err("bad_ip", "Invalid IP address.", ip=ip_str)

    # Loopback
    if ip.is_loopback:
        if not allow_localhost:
            return _err("policy_denied", "Loopback/localhost is denied by policy.", ip=str(ip))
        return None

    # Link-local (includes 169.254.0.0/16). Also blocks common metadata IP.
    if getattr(ip, "is_link_local", False):
        if not allow_private_ips:
            return _err("policy_denied", "Link-local addresses are denied by policy.", ip=str(ip))
        return None

    # Private ranges (RFC1918, ULA)
    if ip.is_private:
        if not allow_private_ips:
            return _err("policy_denied", "Private IP ranges are denied by policy.", ip=str(ip))
        return None

    # Other non-global / special
    if getattr(ip, "is_multicast", False) or getattr(ip, "is_reserved", False) or getattr(ip, "is_unspecified", False):
        return _err("policy_denied", "Non-global IP address is denied by policy.", ip=str(ip))

    return None


def _policy_check_url(
    url: str,
    *,
    allowed_schemes: Optional[list[str]] = None,
    allowed_hosts: Optional[list[str]] = None,
    allow_localhost: bool = False,
    allow_private_ips: bool = False,
) -> Optional[Dict[str, Any]]:
    try:
        parts = urllib.parse.urlsplit(str(url))
    except Exception:
        return _err("bad_url", "Invalid URL.", url=url)

    scheme = str(parts.scheme or "").lower()
    schemes = [s.lower() for s in (allowed_schemes or ["http", "https"]) if isinstance(s, str) and s]
    if scheme not in schemes:
        return _err("policy_denied", "URL scheme denied by policy.", url=url, scheme=scheme, allowed=schemes)

    host = parts.hostname
    if not host:
        return _err("bad_url", "URL missing hostname.", url=url)

    hn = _norm_host(host)

    # Host allowlist (exact match, best-effort)
    if allowed_hosts:
        if hn not in [h.lower() for h in allowed_hosts]:
            return _err("policy_denied", "Host not in allowed_hosts.", host=hn)

    # Explicit localhost name
    if hn == "localhost" and not allow_localhost:
        return _err("policy_denied", "localhost is denied by policy.", host=hn)

    port = int(parts.port or (443 if scheme == "https" else 80))

    # If hostname is an IP literal, check directly.
    try:
        ip_address(hn)
        ips = [hn]
    except Exception:
        resolved = _resolve_host_ips(hn, port)
        if isinstance(resolved, dict):
            # fail-closed
            return resolved
        ips = resolved

    for ip in ips:
        denied = _ip_is_blocked(ip, allow_localhost=bool(allow_localhost), allow_private_ips=bool(allow_private_ips))
        if denied is not None:
            # Include hostname for clarity.
            denied.setdefault("error", {}).setdefault("host", hn)  # type: ignore[attr-defined]
            return denied

    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # pragma: no cover
        raise urllib.error.HTTPError(req.full_url, code, "redirect_blocked", headers, fp)


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, policy_kwargs: dict[str, Any]):
        super().__init__()
        self._policy_kwargs = dict(policy_kwargs or {})

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # pragma: no cover
        denied = _policy_check_url(str(newurl), **self._policy_kwargs)
        if denied is not None:
            raise urllib.error.HTTPError(req.full_url, code, "redirect_policy_denied", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _decode_bytes(data: bytes, content_type: str | None) -> str:
    enc = "utf-8"
    if content_type:
        try:
            ct = content_type.lower()
            if "charset=" in ct:
                enc = ct.split("charset=", 1)[1].split(";", 1)[0].strip() or "utf-8"
        except Exception:
            enc = "utf-8"
    try:
        return data.decode(enc, errors="replace")
    except Exception:
        return data.decode("utf-8", errors="replace")


def http_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    json: Any = None,
    data: Optional[Union[str, bytes]] = None,
    timeout_sec: float = 20,
    max_bytes: int = 1_000_000,
    allow_redirects: bool = False,
    verify_tls: bool = True,
    user_agent: Optional[str] = None,
    retries: int = 0,
    backoff_sec: float = 0.3,
    # policy knobs (usually from tool profile state)
    allow_localhost: bool = False,
    allow_private_ips: bool = False,
    allowed_hosts: Optional[Any] = None,
    allowed_schemes: Optional[Any] = None,
) -> Dict[str, Any]:
    """Perform an HTTP request with SSRF-resistant defaults."""
    u = str(url or "")
    if not u:
        return _err("missing_url", "Missing url.")

    allowed_hosts_list = _parse_allowed_hosts(allowed_hosts)
    schemes_list = None
    if allowed_schemes is not None:
        if isinstance(allowed_schemes, list):
            schemes_list = [str(x).lower() for x in allowed_schemes if isinstance(x, str) and x]
        elif isinstance(allowed_schemes, str) and allowed_schemes.strip():
            schemes_list = [x.strip().lower() for x in allowed_schemes.split(",") if x.strip()]

    denied = _policy_check_url(
        u,
        allowed_schemes=schemes_list,
        allowed_hosts=allowed_hosts_list,
        allow_localhost=bool(allow_localhost),
        allow_private_ips=bool(allow_private_ips),
    )
    if denied is not None:
        return denied

    # Append query params
    try:
        if params and isinstance(params, dict):
            parts = urllib.parse.urlsplit(u)
            q = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            for k, v in params.items():
                if v is None:
                    continue
                if isinstance(v, (list, tuple)):
                    for it in v:
                        q.append((str(k), str(it)))
                else:
                    q.append((str(k), str(v)))
            new_q = urllib.parse.urlencode(q)
            parts = parts._replace(query=new_q)
            u = urllib.parse.urlunsplit(parts)
    except Exception:
        # Keep original URL if param encoding fails
        pass

    m = str(method or "GET").upper().strip()
    if m not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"):
        return _err("bad_method", "Unsupported method.", method=m)

    # Build body
    body: Optional[bytes] = None
    hdrs: Dict[str, str] = {}
    if isinstance(headers, dict):
        for k, v in headers.items():
            if k is None or v is None:
                continue
            hdrs[str(k)] = str(v)

    ua = user_agent or "BlockBusHttp/0.1 (+https://example.invalid)"
    hdrs.setdefault("User-Agent", str(ua))

    if json is not None:
        try:
            body = _json.dumps(json, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        except Exception as e:
            return _err("json_serialize_failed", "Failed to encode json body.", detail=str(e))
    elif data is not None:
        if isinstance(data, bytes):
            body = data
        else:
            body = str(data).encode("utf-8", errors="replace")

    # Timeouts / retries caps
    try:
        tmo = float(timeout_sec)
    except Exception:
        tmo = 20.0
    if tmo <= 0:
        tmo = 20.0

    try:
        cap = int(max_bytes)
    except Exception:
        cap = 1_000_000
    if cap < 0:
        cap = 0

    try:
        r = int(retries)
    except Exception:
        r = 0
    r = max(0, min(r, 3))

    try:
        bo = float(backoff_sec)
    except Exception:
        bo = 0.3
    if bo < 0:
        bo = 0.0

    policy_kwargs = {
        "allowed_schemes": schemes_list,
        "allowed_hosts": allowed_hosts_list,
        "allow_localhost": bool(allow_localhost),
        "allow_private_ips": bool(allow_private_ips),
    }

    handlers = []
    https_handler = None
    try:
        if str(urllib.parse.urlsplit(u).scheme).lower() == "https" and not bool(verify_tls):
            ctx_ssl = ssl.create_default_context()
            ctx_ssl.check_hostname = False
            ctx_ssl.verify_mode = ssl.CERT_NONE
            https_handler = urllib.request.HTTPSHandler(context=ctx_ssl)
    except Exception:
        https_handler = None

    handlers = []
    if bool(allow_redirects):
        handlers.append(_SafeRedirect(policy_kwargs))
    else:
        handlers.append(_NoRedirect())
    if https_handler is not None:
        handlers.append(https_handler)
    opener = urllib.request.build_opener(*handlers)

    req = urllib.request.Request(u, data=body, method=m)
    for k, v in hdrs.items():
        try:
            req.add_header(str(k), str(v))
        except Exception:
            continue

    last_err: Optional[Dict[str, Any]] = None
    start = time.time()

    for attempt in range(r + 1):
        try:
            with opener.open(req, timeout=tmo) as resp:
                status = getattr(resp, "status", None)
                final_url = getattr(resp, "geturl", lambda: u)()
                resp_headers = {str(k).lower(): str(v) for k, v in getattr(resp, "headers", {}).items()}
                ctype = resp_headers.get("content-type")

                raw = b""
                if m != "HEAD" and cap > 0:
                    raw = resp.read(cap + 1)
                bytes_len = int(len(raw))
                truncated = False
                if bytes_len > cap:
                    raw = raw[:cap]
                    bytes_len = cap
                    truncated = True

                text = _decode_bytes(raw, ctype)

                js = None
                if bytes_len > 0:
                    looks_json = False
                    if ctype and "application/json" in ctype.lower():
                        looks_json = True
                    else:
                        st = text.lstrip()
                        if st.startswith("{") or st.startswith("["):
                            looks_json = True
                    if looks_json:
                        try:
                            js = _json.loads(text)
                            js = _to_json_compat(js)
                        except Exception:
                            js = None

                out = {
                    "ok": True,
                    "status": int(status) if isinstance(status, int) else None,
                    "url": str(final_url or u),
                    "headers": resp_headers,
                    "text": text,
                    "bytes": int(bytes_len),
                    "content_type": str(ctype) if ctype is not None else None,
                    "json": js,
                    "truncated": bool(truncated),
                    "error": None,
                    "elapsed_ms": int((time.time() - start) * 1000),
                }
                return out

        except urllib.error.HTTPError as e:
            # redirect blocked or HTTP error; read capped body if present.
            try:
                status = int(getattr(e, "code", 0) or 0)
            except Exception:
                status = None
            try:
                final_url = str(getattr(e, "geturl", lambda: u)() or u)
            except Exception:
                final_url = u

            # Redirect policy errors: treat as denied.
            if str(getattr(e, "msg", "") or "") in ("redirect_blocked", "redirect_policy_denied") or status in (301, 302, 303, 307, 308):
                return {
                    "ok": False,
                    "status": status,
                    "url": final_url,
                    "headers": {str(k).lower(): str(v) for k, v in (getattr(e, "headers", {}) or {}).items()},
                    "text": "",
                    "bytes": 0,
                    "content_type": None,
                    "json": None,
                    "truncated": False,
                    "error": {"code": "redirect_blocked", "message": "Redirects are blocked by policy."},
                    "elapsed_ms": int((time.time() - start) * 1000),
                }

            # For non-redirect HTTP errors, include status and body (capped).
            raw = b""
            try:
                if cap > 0:
                    raw = e.read(cap + 1)
            except Exception:
                raw = b""
            bytes_len = int(len(raw))
            truncated = False
            if bytes_len > cap:
                raw = raw[:cap]
                bytes_len = cap
                truncated = True
            hdrs_out = {str(k).lower(): str(v) for k, v in (getattr(e, "headers", {}) or {}).items()}
            ctype = hdrs_out.get("content-type")
            text = _decode_bytes(raw, ctype)
            return {
                "ok": False,
                "status": status,
                "url": final_url,
                "headers": hdrs_out,
                "text": text,
                "bytes": int(bytes_len),
                "content_type": str(ctype) if ctype is not None else None,
                "json": None,
                "truncated": bool(truncated),
                "error": {"code": "http_error", "message": f"HTTP error {status}"},
                "elapsed_ms": int((time.time() - start) * 1000),
            }

        except urllib.error.URLError as e:
            # network error; maybe retry
            last_err = _err("network_error", "Network error.", detail=str(getattr(e, "reason", e)))
        except Exception as e:
            last_err = _err("request_failed", "Request failed.", detail=str(e))

        if attempt < r:
            time.sleep(bo * (2**attempt))
            continue
        break

    # If we got here, all attempts failed.
    if last_err is None:
        last_err = _err("request_failed", "Request failed.")
    # Normalize to requested output shape
    err = last_err.get("error") if isinstance(last_err, dict) else {"code": "request_failed", "message": "Request failed"}
    return {
        "ok": False,
        "status": None,
        "url": u,
        "headers": {},
        "text": "",
        "bytes": 0,
        "content_type": None,
        "json": None,
        "truncated": False,
        "error": err,
        "elapsed_ms": int((time.time() - start) * 1000),
    }


def http_get_json(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 20,
    max_bytes: int = 1_000_000,
    verify_tls: bool = True,
    # policy knobs
    allow_localhost: bool = False,
    allow_private_ips: bool = False,
    allowed_hosts: Optional[Any] = None,
    allowed_schemes: Optional[Any] = None,
) -> Dict[str, Any]:
    hdrs = dict(headers or {})
    hdrs.setdefault("Accept", "application/json")
    r = http_request(
        url=url,
        method="GET",
        headers=hdrs,
        params=params,
        timeout_sec=timeout_sec,
        max_bytes=max_bytes,
        verify_tls=verify_tls,
        allow_localhost=allow_localhost,
        allow_private_ips=allow_private_ips,
        allowed_hosts=allowed_hosts,
        allowed_schemes=allowed_schemes,
    )
    if not r.get("ok"):
        return {"ok": False, "value": None, "status": r.get("status"), "error": r.get("error")}
    if r.get("json") is None:
        return {"ok": False, "value": None, "status": r.get("status"), "error": {"code": "json_missing", "message": "Response JSON not available."}}
    return {"ok": True, "value": r.get("json"), "status": r.get("status"), "error": None}


def http_head(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout_sec: float = 20,
    allow_redirects: bool = False,
    verify_tls: bool = True,
    # policy knobs
    allow_localhost: bool = False,
    allow_private_ips: bool = False,
    allowed_hosts: Optional[Any] = None,
    allowed_schemes: Optional[Any] = None,
) -> Dict[str, Any]:
    r = http_request(
        url=url,
        method="HEAD",
        headers=headers,
        timeout_sec=timeout_sec,
        max_bytes=0,
        allow_redirects=allow_redirects,
        verify_tls=verify_tls,
        allow_localhost=allow_localhost,
        allow_private_ips=allow_private_ips,
        allowed_hosts=allowed_hosts,
        allowed_schemes=allowed_schemes,
    )
    if not r.get("ok"):
        return {"ok": False, "status": r.get("status"), "headers": r.get("headers") or {}, "error": r.get("error")}
    return {"ok": True, "status": r.get("status"), "headers": r.get("headers") or {}, "error": None}


@dataclass
class HTTPProvider:
    """ToolProvider for blockbus-http."""

    name: str = "blockbus-http"
    allow_localhost_default: bool = False
    allow_private_ips_default: bool = False
    allowed_hosts_default: Optional[list[str]] = None
    allowed_schemes_default: list[str] = None  # type: ignore[assignment]
    max_bytes_default: int = 1_000_000
    default_timeout_sec: float = 20.0
    verify_tls_default: bool = True

    def __post_init__(self):
        if self.allowed_schemes_default is None:
            self.allowed_schemes_default = ["http", "https"]

    def list_tools(self) -> Iterable[str]:
        return ["http.request", "http.get_json", "http.head"]

    def call_tool(self, tool_name: str, args: Dict[str, Any]) -> Any:
        nm = str(tool_name)
        a_in = dict(args or {})

        base: Dict[str, Any] = {}
        base.setdefault("allow_localhost", bool(self.allow_localhost_default))
        base.setdefault("allow_private_ips", bool(self.allow_private_ips_default))
        base.setdefault("allowed_hosts", self.allowed_hosts_default)
        base.setdefault("allowed_schemes", self.allowed_schemes_default)

        if nm == "http.request":
            a = dict(base)
            a.update(a_in)
            a.setdefault("timeout_sec", float(self.default_timeout_sec))
            a.setdefault("max_bytes", int(self.max_bytes_default))
            a.setdefault("verify_tls", bool(self.verify_tls_default))
            return http_request(**a)

        if nm == "http.get_json":
            a = dict(base)
            a.update(a_in)
            a.setdefault("timeout_sec", float(self.default_timeout_sec))
            a.setdefault("max_bytes", int(self.max_bytes_default))
            a.setdefault("verify_tls", bool(self.verify_tls_default))
            return http_get_json(**a)

        if nm == "http.head":
            a = dict(base)
            a.update(a_in)
            a.setdefault("timeout_sec", float(self.default_timeout_sec))
            a.setdefault("verify_tls", bool(self.verify_tls_default))
            return http_head(**a)

        raise KeyError(f"Unknown tool: {nm}")

    def list_tool_specs(self) -> Dict[str, Dict[str, Any]]:
        common_state = {
            "allow_localhost": {"type": "boolean", "description": "Allow localhost/loopback (DANGEROUS)", "optional": True},
            "allow_private_ips": {"type": "boolean", "description": "Allow private/link-local IPs (DANGEROUS)", "optional": True},
            "allowed_hosts": {"type": "array", "items": {"type": "string"}, "description": "Host allowlist (exact match)", "optional": True},
            "allowed_schemes": {"type": "array", "items": {"type": "string"}, "description": "Allowed URL schemes", "optional": True},
        }
        return {
            "http.request": {
                "schema": "tool.spec/v1",
                "name": "http.request",
                "summary": "HTTP request (SSRF-resistant by default).",
                "inputs": {
                    "method": {"type": "string", "optional": True},
                    "url": {"type": "string"},
                    "headers": {"type": "object", "optional": True},
                    "params": {"type": "object", "optional": True},
                    "json": {"type": "any", "optional": True},
                    "data": {"type": "string", "optional": True},
                    "timeout_sec": {"type": "number", "optional": True},
                    "max_bytes": {"type": "integer", "optional": True},
                    "allow_redirects": {"type": "boolean", "optional": True},
                    "verify_tls": {"type": "boolean", "optional": True},
                    "user_agent": {"type": "string", "optional": True},
                    "retries": {"type": "integer", "optional": True},
                    "backoff_sec": {"type": "number", "optional": True},
                    **common_state,
                },
            },
            "http.get_json": {
                "schema": "tool.spec/v1",
                "name": "http.get_json",
                "summary": "GET JSON convenience wrapper.",
                "inputs": {
                    "url": {"type": "string"},
                    "headers": {"type": "object", "optional": True},
                    "params": {"type": "object", "optional": True},
                    "timeout_sec": {"type": "number", "optional": True},
                    "max_bytes": {"type": "integer", "optional": True},
                    **common_state,
                },
            },
            "http.head": {
                "schema": "tool.spec/v1",
                "name": "http.head",
                "summary": "HEAD request returning status + headers.",
                "inputs": {
                    "url": {"type": "string"},
                    "headers": {"type": "object", "optional": True},
                    "timeout_sec": {"type": "number", "optional": True},
                    "allow_redirects": {"type": "boolean", "optional": True},
                    **common_state,
                },
            },
        }


def register_tools(hub=None):
    """Entrypoint hook for group `blockbus.tools`.

    ToolHub.load_entrypoints calls this with no args; we return a ToolProvider.
    For tests/manual wiring, you can pass a ToolHub instance to register local tools.
    """
    if hub is None:
        return HTTPProvider()

    try:
        from blockbus.tools import ToolHub as _Hub
    except Exception:
        _Hub = None  # type: ignore

    if _Hub is not None and isinstance(hub, _Hub):
        hub.register("http.request", http_request, origin_dist="blockbus-http", origin_group="blockbus.tools", origin_ep_name="http")
        hub.register("http.get_json", http_get_json, origin_dist="blockbus-http", origin_group="blockbus.tools", origin_ep_name="http")
        hub.register("http.head", http_head, origin_dist="blockbus-http", origin_group="blockbus.tools", origin_ep_name="http")
    return hub
