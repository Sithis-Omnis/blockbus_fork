\
from __future__ import annotations

"""Filesystem tools for BlockBus (sandboxed by default).

Security properties
-------------------
- Default sandbox root is the current working directory (expected to be the project root).
- Absolute paths and path traversal are denied unless allow_outside_root=True.
- Reads are capped by max_bytes; globs by max_items.
- Tools never throw (best-effort): they return {ok:false, error:{code,message}}.
"""

import json
import os
import glob as _glob
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Union


JsonValue = Union[None, bool, int, float, str, list["JsonValue"], dict[str, "JsonValue"]]


def _is_json_compat(v: Any, *, max_depth: int = 50) -> bool:
    """Conservative JSON-compatibility check (bounded recursion)."""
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
    """Best-effort conversion to JSON-compatible values."""
    if _is_json_compat(v):
        return v  # type: ignore[return-value]
    if isinstance(v, Path):
        return str(v)
    if isinstance(v, (set, tuple)):
        return [_to_json_compat(x) for x in list(v)]
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return str(v)


def _err(code: str, message: str, **extra: Any) -> Dict[str, Any]:
    e: Dict[str, Any] = {"code": str(code), "message": str(message)}
    for k, v in (extra or {}).items():
        if v is None:
            continue
        e[str(k)] = _to_json_compat(v)
    return {"ok": False, "error": e}


def _deny_if_traversal(path: str, *, allow_outside_root: bool) -> Optional[Dict[str, Any]]:
    if allow_outside_root:
        return None
    try:
        p = Path(path)
        if ".." in p.parts:
            return _err("path_traversal", "Path traversal ('..') is not allowed in sandbox mode.", path=path)
    except Exception:
        return _err("bad_path", "Invalid path.", path=path)
    return None


def _resolve(path: str, *, root: Optional[Union[str, Path]] = None, allow_outside_root: bool = False) -> Union[Path, Dict[str, Any]]:
    p_str = str(path or "")
    if not p_str:
        return _err("missing_path", "Missing path.")
    trav = _deny_if_traversal(p_str, allow_outside_root=allow_outside_root)
    if trav is not None:
        return trav

    root_path = Path(root).expanduser() if root is not None else Path(os.getcwd())
    try:
        root_res = root_path.resolve()
    except Exception:
        root_res = Path(os.getcwd()).resolve()

    p = Path(p_str).expanduser()
    if p.is_absolute():
        if not allow_outside_root:
            return _err("absolute_path_denied", "Absolute paths are denied in sandbox mode.", path=p_str)
        try:
            return p.resolve()
        except Exception:
            return _err("bad_path", "Invalid absolute path.", path=p_str)

    try:
        target = (root_res / p).resolve()
    except Exception:
        return _err("bad_path", "Invalid path.", path=p_str)

    if not allow_outside_root:
        try:
            target.relative_to(root_res)
        except Exception:
            return _err("path_outside_root", "Path is outside sandbox root.", path=p_str, root=str(root_res))
    return target


def fs_read_text(
    path: str,
    encoding: str = "utf-8",
    max_bytes: int = 1_000_000,
    root: Optional[str] = None,
    allow_outside_root: bool = False,
) -> Dict[str, Any]:
    resolved = _resolve(path, root=root, allow_outside_root=bool(allow_outside_root))
    if isinstance(resolved, dict):
        return resolved
    try:
        with open(resolved, "rb") as f:
            data = f.read(int(max_bytes) + 1)
        if len(data) > int(max_bytes):
            return _err("file_too_large", "File exceeds max_bytes cap.", path=str(resolved), max_bytes=int(max_bytes))
        text = data.decode(str(encoding), errors="replace")
        return {"ok": True, "text": text, "path": str(resolved)}
    except FileNotFoundError:
        return _err("not_found", "File not found.", path=str(resolved))
    except Exception as e:
        return _err("read_failed", "Failed to read file.", path=str(resolved), detail=str(e))


def fs_write_text(
    path: str,
    text: str,
    encoding: str = "utf-8",
    overwrite: bool = False,
    root: Optional[str] = None,
    allow_outside_root: bool = False,
) -> Dict[str, Any]:
    resolved = _resolve(path, root=root, allow_outside_root=bool(allow_outside_root))
    if isinstance(resolved, dict):
        return resolved
    try:
        if resolved.exists() and not bool(overwrite):
            return _err("exists", "File exists and overwrite=false.", path=str(resolved))
        if not resolved.parent.exists():
            return _err("missing_parent", "Parent directory does not exist.", path=str(resolved), parent=str(resolved.parent))
        data = ("" if text is None else str(text)).encode(str(encoding), errors="replace")
        with open(resolved, "wb") as f:
            f.write(data)
        return {"ok": True, "bytes": int(len(data)), "path": str(resolved)}
    except Exception as e:
        return _err("write_failed", "Failed to write file.", path=str(resolved), detail=str(e))


def fs_glob(
    pattern: str,
    max_items: int = 500,
    root: Optional[str] = None,
    allow_outside_root: bool = False,
) -> Dict[str, Any]:
    p_str = str(pattern or "")
    if not p_str:
        return _err("missing_pattern", "Missing glob pattern.")
    trav = _deny_if_traversal(p_str, allow_outside_root=bool(allow_outside_root))
    if trav is not None:
        return trav

    root_path = Path(root).expanduser() if root is not None else Path(os.getcwd())
    try:
        root_res = root_path.resolve()
    except Exception:
        root_res = Path(os.getcwd()).resolve()

    pat = Path(p_str).expanduser()
    if pat.is_absolute():
        if not bool(allow_outside_root):
            return _err("absolute_path_denied", "Absolute patterns are denied in sandbox mode.", pattern=p_str)
        glob_pat = str(pat)
    else:
        glob_pat = str(root_res / p_str)

    try:
        items = _glob.glob(glob_pat, recursive=True)
        out: list[str] = []
        for it in items:
            if len(out) >= int(max_items):
                break
            try:
                rp = Path(it).resolve()
            except Exception:
                continue
            if not bool(allow_outside_root):
                try:
                    rp.relative_to(root_res)
                except Exception:
                    continue
            out.append(str(rp))
        return {"ok": True, "items": out}
    except Exception as e:
        return _err("glob_failed", "Glob failed.", pattern=p_str, detail=str(e))


def fs_read_json(
    path: str,
    max_bytes: int = 1_000_000,
    root: Optional[str] = None,
    allow_outside_root: bool = False,
) -> Dict[str, Any]:
    r = fs_read_text(path, encoding="utf-8", max_bytes=max_bytes, root=root, allow_outside_root=allow_outside_root)
    if not r.get("ok"):
        return r
    try:
        val = json.loads(str(r.get("text") or ""))
        return {"ok": True, "value": _to_json_compat(val), "path": str(r.get("path") or "")}
    except Exception as e:
        return _err("json_parse_failed", "Failed to parse JSON.", path=str(r.get("path") or ""), detail=str(e))


def fs_write_json(
    path: str,
    value: Any,
    indent: int = 2,
    overwrite: bool = False,
    root: Optional[str] = None,
    allow_outside_root: bool = False,
) -> Dict[str, Any]:
    try:
        txt = json.dumps(value, ensure_ascii=False, indent=int(indent))
    except Exception as e:
        return _err("json_serialize_failed", "Failed to serialize JSON.", detail=str(e))
    return fs_write_text(path, txt + "\n", encoding="utf-8", overwrite=overwrite, root=root, allow_outside_root=allow_outside_root)


@dataclass
class FSProvider:
    """ToolProvider for blockbus-fs."""
    root: Optional[str] = None
    allow_outside_root_default: bool = False
    name: str = "blockbus-fs"

    def list_tools(self) -> Iterable[str]:
        return [
            "fs.read_text",
            "fs.write_text",
            "fs.glob",
            "fs.read_json",
            "fs.write_json",
        ]

    def call_tool(self, tool_name: str, args: Dict[str, Any]) -> Any:
        nm = str(tool_name)
        a = dict(args or {})
        a.setdefault("root", self.root)
        a.setdefault("allow_outside_root", bool(self.allow_outside_root_default))
        if nm == "fs.read_text":
            return fs_read_text(**a)
        if nm == "fs.write_text":
            return fs_write_text(**a)
        if nm == "fs.glob":
            return fs_glob(**a)
        if nm == "fs.read_json":
            return fs_read_json(**a)
        if nm == "fs.write_json":
            return fs_write_json(**a)
        raise KeyError(f"Unknown tool: {nm}")

    def list_tool_specs(self) -> Dict[str, Dict[str, Any]]:
        common_state = {
            "root": {"type": "string", "description": "Sandbox root (default: cwd)", "optional": True},
            "allow_outside_root": {"type": "boolean", "description": "Allow paths outside root (DANGEROUS)", "optional": True},
        }
        return {
            "fs.read_text": {
                "schema": "tool.spec/v1",
                "name": "fs.read_text",
                "summary": "Read a text file (sandboxed).",
                "inputs": {"path": {"type": "string"}, "encoding": {"type": "string", "optional": True}, "max_bytes": {"type": "integer", "optional": True}, **common_state},
            },
            "fs.write_text": {
                "schema": "tool.spec/v1",
                "name": "fs.write_text",
                "summary": "Write a text file (sandboxed).",
                "inputs": {"path": {"type": "string"}, "text": {"type": "string"}, "encoding": {"type": "string", "optional": True}, "overwrite": {"type": "boolean", "optional": True}, **common_state},
            },
            "fs.glob": {
                "schema": "tool.spec/v1",
                "name": "fs.glob",
                "summary": "Glob files under sandbox root.",
                "inputs": {"pattern": {"type": "string"}, "max_items": {"type": "integer", "optional": True}, **common_state},
            },
            "fs.read_json": {
                "schema": "tool.spec/v1",
                "name": "fs.read_json",
                "summary": "Read and parse a JSON file (sandboxed).",
                "inputs": {"path": {"type": "string"}, "max_bytes": {"type": "integer", "optional": True}, **common_state},
            },
            "fs.write_json": {
                "schema": "tool.spec/v1",
                "name": "fs.write_json",
                "summary": "Write JSON to a file (sandboxed).",
                "inputs": {"path": {"type": "string"}, "value": {"type": "any"}, "indent": {"type": "integer", "optional": True}, "overwrite": {"type": "boolean", "optional": True}, **common_state},
            },
        }


def register_tools(hub=None):
    """Entrypoint hook for group `blockbus.tools`.

    ToolHub.load_entrypoints calls this function with no args; we return a ToolProvider.
    For tests/manual wiring, you can pass a ToolHub instance to register local tools.
    """
    if hub is None:
        return FSProvider()
    try:
        from blockbus.tools import ToolHub as _Hub
    except Exception:
        _Hub = None  # type: ignore
    if _Hub is not None and isinstance(hub, _Hub):
        hub.register("fs.read_text", fs_read_text, origin_dist="blockbus-fs", origin_group="blockbus.tools", origin_ep_name="fs")
        hub.register("fs.write_text", fs_write_text, origin_dist="blockbus-fs", origin_group="blockbus.tools", origin_ep_name="fs")
        hub.register("fs.glob", fs_glob, origin_dist="blockbus-fs", origin_group="blockbus.tools", origin_ep_name="fs")
        hub.register("fs.read_json", fs_read_json, origin_dist="blockbus-fs", origin_group="blockbus.tools", origin_ep_name="fs")
        hub.register("fs.write_json", fs_write_json, origin_dist="blockbus-fs", origin_group="blockbus.tools", origin_ep_name="fs")
    return hub
