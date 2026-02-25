from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import tempfile

from blockbus.circuit import runtime_execute as rt
from blockbus.tools import ToolHub
from blockbus.packs.provenance import OriginRef


def _add_pack_to_syspath() -> Path:
    repo = Path(__file__).resolve().parents[1]
    pack_src = repo / "packs" / "blockbus-http" / "src"
    if str(pack_src) not in sys.path:
        sys.path.insert(0, str(pack_src))
    return pack_src


class _Handler(BaseHTTPRequestHandler):
    server_version = "BlockBusHTTPTest/0.1"

    def do_HEAD(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("X-Test", "1")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/json"):
            body = json.dumps({"ok": True, "items": [{"title": "A"}, {"title": "B"}]}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/big"):
            body = ("x" * 1000).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):  # pragma: no cover
        return


def _start_server() -> tuple[HTTPServer, int]:
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    port = int(srv.server_address[1])
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    # tiny wait to reduce flakiness
    time.sleep(0.05)
    return srv, port


def test_http_policy_denies_unsafe_by_default():
    _add_pack_to_syspath()
    from blockbus_http import tools as ht  # type: ignore

    # scheme denied
    r = ht.http_request("file:///etc/passwd")
    assert r["ok"] is False
    assert r["error"]["code"] == "policy_denied"

    # private ip denied
    r2 = ht.http_head("http://10.0.0.1/")
    assert r2["ok"] is False
    assert r2["error"]["code"] == "policy_denied"

    # localhost denied
    r3 = ht.http_head("http://127.0.0.1:1/")
    assert r3["ok"] is False
    assert r3["error"]["code"] == "policy_denied"


def test_http_local_server_allowed_with_opt_in_and_caps():
    _add_pack_to_syspath()
    from blockbus_http import tools as ht  # type: ignore

    srv, port = _start_server()
    try:
        url = f"http://127.0.0.1:{port}/json"
        r = ht.http_get_json(url, allow_localhost=True, timeout_sec=5)
        assert r["ok"] is True
        assert r["value"]["ok"] is True
        assert r["value"]["items"][0]["title"] == "A"

        # cap / truncation
        rb = ht.http_request(f"http://127.0.0.1:{port}/big", allow_localhost=True, max_bytes=20, timeout_sec=5)
        assert rb["ok"] is True
        assert rb["truncated"] is True
        assert rb["bytes"] == 20

    finally:
        srv.shutdown()


def test_http_pack_integrates_with_tools_batch_and_output_json():
    _add_pack_to_syspath()
    from blockbus_http.tools import HTTPProvider  # type: ignore

    srv, port = _start_server()
    try:
        hub = ToolHub()
        prov = HTTPProvider(allow_localhost_default=True)
        hub.add_provider(prov, origin=OriginRef(dist="blockbus-http", group="blockbus.tools", ep_name="http"))

        class DummyCtx:
            tools = hub
            tool_profiles = {}

        env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}

        rt._op_tools_batch(
            {
                "calls": [
                    {"id": "a", "name": "http.head", "args": {"url": f"http://127.0.0.1:{port}/json"}},
                    {"id": "b", "name": "http.head", "args": {"url": f"http://127.0.0.1:{port}/big"}},
                ],
                "aggregate": True,
                "set_primary": "aggregate",
            },
            env,
            DummyCtx(),
        )

        rt._op_output_json({"select": "primary", "overwrite": True}, env, DummyCtx())

        assert env["output"]["json"]["count"] == 2
        assert env["output"]["json"]["items"][0]["result"]["status"] == 200
        assert env["output"]["json"]["items"][1]["result"]["status"] == 200

    finally:
        srv.shutdown()
