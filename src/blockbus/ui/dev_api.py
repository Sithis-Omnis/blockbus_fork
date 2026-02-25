from __future__ import annotations

"""Dev-only API for the optional no-code UI.

Why this exists
---------------
The UI shipped in ./ui is a static Vite/ReactFlow app.
Browsers cannot spawn local Python processes, so *direct* execution from the UI
requires an HTTP bridge.

This module provides a tiny HTTP server (stdlib only) exposing:

- GET  /api/dev/ping      -> {ok:true}
- POST /api/dev/run       -> run a provided IR graph in-process (dev only)

Security posture
----------------
- The server is *off by default*. You must start it explicitly.
- Even when started, /api/dev/run is disabled unless allow_run=True.
- The UI should require an explicit "DEV" checkbox before calling it.

This is intentionally minimal and best-effort; it is not meant for production.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from ..project import Project
from ..secrets import load_secrets
from ..ir import graph_from_dict
from ..runtime.artifacts import (
    default_run_id,
    make_run_dir,
    write_graph_json,
    write_state_json,
)
from ..runtime.run import run_graph
from ..utils import dotted_get
from ..macroblocks import load_blocks_from_project_root, merge_blocks, expand_blocks_in_graph_dict
from ..ir.validate import validate_graph
from ..catalog_ui import build_ui_catalog
from .catalog_defaults import project_defaults
from .hints import build_ui_hints
from ..packs.identity import build_pack_index

SESSIONS: Dict[str, Any] = {}

def _json_response(handler: BaseHTTPRequestHandler, code: int, obj: Any, *, cors_origin: str = "*") -> None:
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Access-Control-Allow-Origin", cors_origin)
    handler.send_header("Access-Control-Allow-Headers", "content-type,x-blockbus-dev-run,x-blockbus-dev-write")
    handler.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
    handler.end_headers()
    handler.wfile.write(data)


def _read_json(handler: BaseHTTPRequestHandler) -> Tuple[bool, Any]:
    try:
        n = int(handler.headers.get("Content-Length", "0") or "0")
    except Exception:
        n = 0
    raw = handler.rfile.read(n) if n > 0 else b""
    if not raw:
        return True, {}
    try:
        return True, json.loads(raw.decode("utf-8"))
    except Exception as e:
        return False, {"error": f"invalid json: {e!r}"}


@dataclass
class DevApiConfig:
    project_path: Path
    allow_run: bool = False
    allow_write_artifacts: bool = True
    cors_origin: str = "*"
    require_header: bool = True


def serve_dev_api(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    project_path: Path,
    allow_run: bool = False,
    allow_write_artifacts: bool = True,
    cors_origin: str = "*",
    require_header: bool = True,
) -> None:
    cfg = DevApiConfig(
        project_path=project_path,
        allow_run=allow_run,
        allow_write_artifacts=allow_write_artifacts,
        cors_origin=cors_origin,
        require_header=require_header,
    )

    class Handler(BaseHTTPRequestHandler):
        def do_OPTIONS(self):  # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", cfg.cors_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "content-type,x-blockbus-dev-run,x-blockbus-dev-write")
            self.end_headers()

        def do_GET(self):  # noqa: N802
            if self.path.rstrip("/") == "/api/dev/hub":
                try:
                    from ..packs.identity import build_pack_index, get_pack_manifest, canonical_key
                    from ..project import Project

                    root = cfg.project_path
                    try:
                        proj = Project.load(root)
                        allow = proj.plugin_allow
                    except Exception:
                        allow = []

                    allow_mode = bool(allow)
                    idx = build_pack_index()
                    allow_dists = {canonical_key(tok, idx) for tok in allow} if allow_mode else set()

                    hub_packs = []
                    for dist, item in idx.items():
                        enabled = (not allow_mode) or (dist in allow_dists)
                        mf = get_pack_manifest(dist, index=idx)
                        caps = list(getattr(mf, "capabilities", []) or []) if mf else []
                        hub_packs.append({
                            "dist": dist,
                            "capabilities": caps,
                            "enabled": bool(enabled),
                            "verified": True
                        })
                    return _json_response(self, 200, {"ok": True, "packs": hub_packs}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    return _json_response(self, 500, {"ok": False, "error": str(e)}, cors_origin=cfg.cors_origin)

            if self.path.rstrip("/") == "/api/dev/ping":
                return _json_response(self, 200, {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}, cors_origin=cfg.cors_origin)

            if self.path.rstrip("/") == "/api/dev/catalog":
                try:
                    root = cfg.project_path
                    load_secrets(root)
                    proj = Project.load(root)
                    cat = build_ui_catalog(proj)
                    defaults = project_defaults(proj)
                    ui_hints = build_ui_hints(defaults)
                    return _json_response(self, 200, {"ok": True, "catalog": cat, "project_defaults": defaults, "ui_hints": ui_hints}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load catalog", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if self.path.rstrip("/") == "/api/dev/project":
                try:
                    root = cfg.project_path
                    proj = Project.load(root)
                    defaults = project_defaults(proj)
                    return _json_response(self, 200, {"ok": True, "project": defaults}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load project", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if self.path.rstrip("/") == "/api/dev/packs":
                try:
                    from ..packs.identity import build_pack_index, get_pack_manifest, canonical_key
                    from ..project import Project

                    # Load project to check allowlist
                    root = cfg.project_path
                    try:
                        proj = Project.load(root)
                        allow = proj.plugin_allow
                    except Exception:
                        allow = []

                    allow_mode = bool(allow)
                    idx = build_pack_index()
                    allow_dists = {canonical_key(tok, idx) for tok in allow} if allow_mode else set()

                    packs = []
                    for dist, item in idx.items():
                        enabled = (not allow_mode) or (dist in allow_dists)
                        mf = get_pack_manifest(dist, index=idx)

                        provides = {}
                        version = ""
                        homepage = ""
                        caps = []
                        if mf:
                            provides = dict(getattr(mf, "provides", None) or {})
                            version = str(getattr(mf, "version", "") or "")
                            homepage = str(getattr(mf, "homepage", "") or "")
                            caps = list(getattr(mf, "capabilities", []) or [])

                        packs.append(
                            {
                                "dist": dist,
                                "enabled": bool(enabled),
                                "version": version,
                                "homepage": homepage,
                                "capabilities": caps,
                                "provides": provides,
                                "pack_ids": list(item.pack_ids or []),
                                "entrypoints_by_group": dict(item.entrypoints_by_group or {}),
                            }
                        )
                    return _json_response(self, 200, {"ok": True, "packs": packs}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    return _json_response(self, 500, {"ok": False, "error": "failed to list packs", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if self.path.rstrip("/") == "/api/dev/blocks":
                try:
                    root = cfg.project_path
                    blocks_file = load_blocks_from_project_root(root)
                    return _json_response(
                        self,
                        200,
                        {"ok": True, "blocks": blocks_file, "write_enabled": bool(cfg.allow_write_artifacts)},
                        cors_origin=cfg.cors_origin,
                    )
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load blocks", "details": repr(e)}, cors_origin=cfg.cors_origin)
            return _json_response(self, 404, {"ok": False, "error": "not found"}, cors_origin=cfg.cors_origin)

        def do_POST(self):  # noqa: N802
            p = self.path.rstrip("/")

            if p == "/api/dev/run/start":
                if not cfg.allow_run:
                    return _json_response(self, 403, {"ok": False, "error": "dev run disabled"}, cors_origin=cfg.cors_origin)
                ok, payload = _read_json(self)
                if not ok: return _json_response(self, 400, {"ok": False, **payload}, cors_origin=cfg.cors_origin)

                graph_obj = payload.get("graph")
                input_text = str(payload.get("input_text", ""))
                run_id = str(payload.get("run_id") or "").strip() or default_run_id()

                try:
                    root = cfg.project_path
                    load_secrets(root)
                    proj = Project.load(root)
                    g = graph_from_dict(graph_obj)
                    from ..circuit.runtime_execute import exec_ir_node
                    from ..circuit.expr import safe_eval
                    from ..core.kernel import RuntimeKernel
                    from ..core.state import RunState

                    kernel = RuntimeKernel(
                        eval_edge=lambda c, e: bool(safe_eval(c, e)),
                        edge_strategy=payload.get("edge_strategy", "first")
                    )
                    st, frontier = kernel.prepare(g, state=RunState({"input": {"text": input_text}}))

                    SESSIONS[run_id] = {
                        "kernel": kernel,
                        "graph": g,
                        "state": st,
                        "frontier": frontier,
                        "proj": proj,
                        "exec": exec_ir_node
                    }

                    return _json_response(self, 200, {
                        "ok": True,
                        "run_id": run_id,
                        "status": "ready",
                        "frontier": frontier.queue
                    }, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": str(e)}, cors_origin=cfg.cors_origin)

            if p == "/api/dev/run/step":
                ok, payload = _read_json(self)
                run_id = payload.get("run_id")
                if not run_id or run_id not in SESSIONS:
                    return _json_response(self, 404, {"ok": False, "error": "session not found"}, cors_origin=cfg.cors_origin)

                sess = SESSIONS[run_id]
                try:
                    ok = sess["kernel"].step(sess["graph"], sess["frontier"], sess["state"], sess["proj"], sess["exec"])
                    return _json_response(self, 200, {
                        "ok": True,
                        "stepped": ok,
                        "finished": sess["frontier"].finished,
                        "current_node": sess["state"].bb.get("current_node_id"),
                        "frontier": sess["frontier"].queue,
                        "state": {k:v for k,v in sess["state"].items() if k != "_bb"}
                    }, cors_origin=cfg.cors_origin)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    return _json_response(self, 500, {"ok": False, "error": str(e)}, cors_origin=cfg.cors_origin)

            if p == "/api/dev/run/status":
                ok, payload = _read_json(self)
                run_id = payload.get("run_id")
                if not run_id or run_id not in SESSIONS:
                    return _json_response(self, 404, {"ok": False, "error": "session not found"}, cors_origin=cfg.cors_origin)
                sess = SESSIONS[run_id]
                return _json_response(self, 200, {
                    "ok": True,
                    "finished": sess["frontier"].finished,
                    "frontier": sess["frontier"].queue,
                    "state": {k:v for k,v in sess["state"].items() if k != "_bb"}
                }, cors_origin=cfg.cors_origin)

            if p == "/api/dev/run/stop":
                ok, payload = _read_json(self)
                run_id = payload.get("run_id")
                if run_id in SESSIONS:
                    del SESSIONS[run_id]
                return _json_response(self, 200, {"ok": True}, cors_origin=cfg.cors_origin)

            if p == "/api/dev/blocks":
                if not cfg.allow_write_artifacts:
                    return _json_response(self, 403, {"ok": False, "error": "write disabled (start server with --allow-write-artifacts)"}, cors_origin=cfg.cors_origin)
                if cfg.require_header:
                    if (self.headers.get("X-BlockBus-Dev-Write") or "").strip() != "1":
                        return _json_response(self, 403, {"ok": False, "error": "missing X-BlockBus-Dev-Write: 1"}, cors_origin=cfg.cors_origin)

                ok, payload = _read_json(self)
                if not ok:
                    return _json_response(self, 400, {"ok": False, **payload}, cors_origin=cfg.cors_origin)
                if not isinstance(payload, dict):
                    return _json_response(self, 400, {"ok": False, "error": "payload must be an object"}, cors_origin=cfg.cors_origin)
                blocks_obj = payload.get("blocks")
                if not isinstance(blocks_obj, dict):
                    return _json_response(self, 400, {"ok": False, "error": "payload.blocks must be an object"}, cors_origin=cfg.cors_origin)

                try:
                    root = cfg.project_path
                    out_path = root / ".blockbus" / "blocks.json"
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_text(json.dumps(blocks_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to write blocks", "details": repr(e)}, cors_origin=cfg.cors_origin)
                return _json_response(self, 200, {"ok": True, "written": str(out_path)}, cors_origin=cfg.cors_origin)

            if p != "/api/dev/run":
                return _json_response(self, 404, {"ok": False, "error": "not found"}, cors_origin=cfg.cors_origin)

            if not cfg.allow_run:
                return _json_response(self, 403, {"ok": False, "error": "dev run disabled (start server with --allow-run)"}, cors_origin=cfg.cors_origin)

            if cfg.require_header:
                if (self.headers.get("X-BlockBus-Dev-Run") or "").strip() != "1":
                    return _json_response(self, 403, {"ok": False, "error": "missing X-BlockBus-Dev-Run: 1"}, cors_origin=cfg.cors_origin)

            ok, payload = _read_json(self)
            if not ok:
                return _json_response(self, 400, {"ok": False, **payload}, cors_origin=cfg.cors_origin)
            if not isinstance(payload, dict):
                return _json_response(self, 400, {"ok": False, "error": "payload must be an object"}, cors_origin=cfg.cors_origin)

            graph_obj = payload.get("graph")
            if not isinstance(graph_obj, dict):
                return _json_response(self, 400, {"ok": False, "error": "payload.graph must be a graph object"}, cors_origin=cfg.cors_origin)

            input_text = str(payload.get("input_text") or "")

            export = bool(payload.get("export", False))
            run_id = str(payload.get("run_id") or "").strip() or default_run_id()
            edge_strategy = str(payload.get("edge_strategy") or "first").strip() or "first"
            emit_legacy_edge_fire = bool(payload.get('emit_legacy_edge_fire') or payload.get('emit_legacy_edge_fire'.replace('_','-')) or False)

            # Capture Explain Why data
            explain_data = {}
            for nid, node in (graph_from_dict(graph_obj)).nodes.items():
                explain_data[nid] = {"params": node.params}

            # Load project (secrets + config). This can throw; keep error readable.
            try:
                root = cfg.project_path
                load_secrets(root)
                proj = Project.load(root)
            except Exception as e:
                return _json_response(self, 500, {"ok": False, "error": "failed to load project", "details": repr(e)}, cors_origin=cfg.cors_origin)

            # Expand UI macro blocks (block.use) using payload.blocks and/or project files.
            try:
                blocks_payload = payload.get('blocks')
                blocks_file = load_blocks_from_project_root(root)
                blocks_all = merge_blocks(blocks_file, blocks_payload if isinstance(blocks_payload, dict) else {})
                if blocks_all:
                    graph_obj = expand_blocks_in_graph_dict(graph_obj, blocks_all)
            except Exception:
                pass

            try:
                g = graph_from_dict(graph_obj)
            except Exception as e:
                return _json_response(self, 400, {"ok": False, "error": "invalid graph", "details": repr(e)}, cors_origin=cfg.cors_origin)

            # Preflight validate (fail-safe): block execution if there are errors.
            try:
                issues = validate_graph(proj, g, mode="warn", include_suggestions=False)
            except Exception:
                issues = []
            issues_payload = [
                {
                    "code": i.code,
                    "severity": i.severity,
                    "message": i.message,
                    "data": i.data,
                }
                for i in issues
            ]
            has_error = any(str(it.get("severity")) == "error" for it in issues_payload)
            if has_error:
                return _json_response(
                    self,
                    400,
                    {
                        "ok": False,
                        "error": "graph validation failed",
                        "issues": issues_payload,
                    },
                    cors_origin=cfg.cors_origin,
                )

            events: list[dict] = []

            def sink(ev: dict):
                try:
                    events.append(ev)
                except Exception:
                    return

            # Run
            try:
                st = run_graph(proj, g, input_text=input_text, state={}, event_sink=sink, edge_strategy=edge_strategy, emit_legacy_edge_fire=emit_legacy_edge_fire)
            except Exception as e:
                return _json_response(self, 500, {"ok": False, "error": "run failed", "details": repr(e)}, cors_origin=cfg.cors_origin)

            run_dir = None
            if export and cfg.allow_write_artifacts:
                try:
                    run_dir = make_run_dir(root, run_id)
                    # artifacts
                    write_graph_json(g, run_dir / "graph.json")
                    write_state_json({k:v for k,v in st.items() if k != "_bb"}, run_dir / "state.json")
                    from ..runtime.artifacts import write_explain_why_json
                    write_explain_why_json(explain_data, run_dir / "explain_why.json")
                    # events
                    (run_dir / "events.ndjson").write_text(
                        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + ("\n" if events else ""),
                        encoding="utf-8",
                    )
                except Exception:
                    # soft-fail: keep response ok
                    run_dir = None

            out = dotted_get(st, "output.text", "")
            out_json = dotted_get(st, "output.json", None)
            return _json_response(
                self,
                200,
                {
                    "ok": True,
                    "run_id": run_id,
                    "run_dir": str(run_dir) if run_dir else None,
                    "output": out,
                    "output_json": out_json,
                    "events": events,
                    "state": {},
                    "issues": issues_payload,
                },
                cors_origin=cfg.cors_origin,
            )

    httpd = ThreadingHTTPServer((host, int(port)), Handler)
    httpd.serve_forever()
