from __future__ import annotations

GLOBAL_VERSION = 1

"""Static UI server + Dev API bridge.

This module serves the pre-built UI from ./static and proxies /api/dev/*
to the dev_api handlers.
"""

import json
import mimetypes
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, Set
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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


def _static_response(handler: BaseHTTPRequestHandler, code: int, data: bytes, content_type: str = "application/octet-stream") -> None:
    handler.send_response(code)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(data)))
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


def _read_file_safe(dist_dir: Path, path: str) -> Tuple[bool, Optional[bytes], str]:
    if DIST_OVERRIDE and (dist_dir / path.lstrip("/")).exists():
        p = dist_dir / path.lstrip("/")
    else:
        static = Path(__file__).parent / "static"
        p = static / path.lstrip("/")

    if not p.exists() or not p.is_file():
        return False, None, ""

    try:
        p.resolve().relative_to((dist_dir if DIST_OVERRIDE else Path(__file__).parent / "static").resolve())
    except ValueError:
        return False, None, ""

    ct, _ = mimetypes.guess_type(str(p))
    return True, p.read_bytes(), ct or "application/octet-stream"


DIST_OVERRIDE = None


def serve_ui(
    *,
    host: str = "127.0.0.1",
    port: int = 5173,
    project_path: Path,
    dist_dir: Optional[Path] = None,
    allow_run: bool = False,
    allow_write_artifacts: bool = True,
    cors_origin: str = "*",
    require_header: bool = True,
    watch: bool = False,
) -> None:
    global DIST_OVERRIDE
    DIST_OVERRIDE = dist_dir
    root = project_path

    from .dev_api import DevApiConfig

    cfg = DevApiConfig(
        project_path=root,
        allow_run=allow_run,
        allow_write_artifacts=allow_write_artifacts,
        cors_origin=cors_origin,
        require_header=require_header,
    )

    static_root = dist_dir if dist_dir else Path(__file__).parent / "static"
    index_path = static_root / "index.html"
    index_bytes = index_path.read_bytes() if index_path.exists() else b"UI not found. Build ui/ first."

    class Handler(BaseHTTPRequestHandler):
        def do_OPTIONS(self):  # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", cfg.cors_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "content-type,x-blockbus-dev-run,x-blockbus-dev-write")
            self.end_headers()

        def do_GET(self):  # noqa: N802
            p = self.path.split("?", 1)[0]

            if p.rstrip("/") == "/api/dev/ping":
                return _json_response(self, 200, {"ok": True, "ts": datetime.now(timezone.utc).isoformat(), "version": GLOBAL_VERSION}, cors_origin=cfg.cors_origin)

            if p.rstrip("/") == "/api/dev/catalog":
                try:
                    load_secrets(root)
                    proj = Project.load(root)
                    cat = build_ui_catalog(proj)
                    defaults = project_defaults(proj)
                    ui_hints = build_ui_hints(defaults)
                    return _json_response(self, 200, {"ok": True, "catalog": cat, "project_defaults": defaults, "ui_hints": ui_hints}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load catalog", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if p.rstrip("/") == "/api/dev/project":
                try:
                    proj = Project.load(root)
                    defaults = project_defaults(proj)
                    return _json_response(self, 200, {"ok": True, "project": defaults}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load project", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if p.rstrip("/") == "/api/dev/packs":
                try:
                    from ..packs.identity import build_pack_index, get_pack_manifest

                    idx = build_pack_index()
                    packs = []
                    for dist, item in idx.items():
                        enabled = item.enabled
                        try:
                            mf = get_pack_manifest(dist)
                        except Exception:
                            mf = None
                        caps = []
                        provides = {}
                        version = ""
                        homepage = ""
                        if mf is not None:
                            try:
                                caps = list(getattr(mf, "capabilities", None) or [])
                            except Exception:
                                caps = []
                            try:
                                provides = dict(getattr(mf, "provides", None) or {})
                            except Exception:
                                provides = {}
                            try:
                                version = str(getattr(mf, "version", "") or "")
                            except Exception:
                                version = ""
                            try:
                                homepage = str(getattr(mf, "homepage", "") or "")
                            except Exception:
                                homepage = ""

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
                    return _json_response(self, 500, {"ok": False, "error": "failed to list packs", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if p.rstrip("/") == "/api/dev/blocks":
                try:
                    blocks_file = load_blocks_from_project_root(root)
                    return _json_response(self, 200, {"ok": True, "blocks": blocks_file, "write_enabled": bool(cfg.allow_write_artifacts)}, cors_origin=cfg.cors_origin)
                except Exception as e:
                    return _json_response(self, 500, {"ok": False, "error": "failed to load blocks", "details": repr(e)}, cors_origin=cfg.cors_origin)

            if p.startswith("/api/"):
                return _json_response(self, 404, {"ok": False, "error": "not found"}, cors_origin=cfg.cors_origin)

            if p in ("", "/"):
                return _static_response(self, 200, index_bytes, content_type="text/html; charset=utf-8")

            ok, data, ct = _read_file_safe(cfg.dist_dir, p)
            if ok and data is not None:
                return _static_response(self, 200, data, content_type=ct)

            return _static_response(self, 200, index_bytes, content_type="text/html; charset=utf-8")

        def do_POST(self):  # noqa: N802
            p = self.path.split("?", 1)[0]
            # Mirror some essential dev_api do_POST for combined server
            pass

    if watch: start_watcher(root)
    httpd = ThreadingHTTPServer((host, int(port)), Handler)
    httpd.serve_forever()

def start_watcher(root: Path, interval: float = 1.0):
    global GLOBAL_VERSION
    last_mtimes = {}

    def get_mtimes():
        mtimes = {}
        targets = []
        if (root / "circuits").exists():
            targets.extend(list((root / "circuits").glob("*.yaml")))
        if (root / "blockbus.toml").exists():
            targets.append(root / "blockbus.toml")
        for t in targets:
            try:
                mtimes[str(t)] = t.stat().st_mtime
            except Exception:
                pass
        return mtimes

    last_mtimes = get_mtimes()

    def run_watch():
        global GLOBAL_VERSION
        nonlocal last_mtimes
        while True:
            time.sleep(interval)
            cur = get_mtimes()
            if cur != last_mtimes:
                GLOBAL_VERSION += 1
                last_mtimes = cur
                print(f"Hot reload: project changed (version {GLOBAL_VERSION})")

    t = threading.Thread(target=run_watch, daemon=True)
    t.start()
