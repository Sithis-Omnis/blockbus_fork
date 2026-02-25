from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from blockbus.circuit import runtime_execute as rt
from blockbus.tools import ToolHub
from blockbus.packs.provenance import OriginRef


def _add_pack_to_syspath() -> Path:
    repo = Path(__file__).resolve().parents[1]
    pack_src = repo / "packs" / "blockbus-fs" / "src"
    if str(pack_src) not in sys.path:
        sys.path.insert(0, str(pack_src))
    return pack_src


def test_fs_tools_security_and_caps():
    _add_pack_to_syspath()
    from blockbus_fs import tools as fst  # type: ignore

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "notes").mkdir()
        (root / "notes" / "a.txt").write_text("hello", encoding="utf-8")

        # ok read
        r = fst.fs_read_text("notes/a.txt", root=str(root))
        assert r["ok"] is True
        assert r["text"] == "hello"

        # traversal denied
        r2 = fst.fs_read_text("../a.txt", root=str(root))
        assert r2["ok"] is False
        assert r2["error"]["code"] in ("path_traversal", "path_outside_root")

        # absolute denied
        r3 = fst.fs_read_text("/etc/passwd", root=str(root))
        assert r3["ok"] is False
        assert r3["error"]["code"] == "absolute_path_denied"

        # cap enforced
        big = "x" * 200
        (root / "notes" / "big.txt").write_text(big, encoding="utf-8")
        r4 = fst.fs_read_text("notes/big.txt", root=str(root), max_bytes=10)
        assert r4["ok"] is False
        assert r4["error"]["code"] == "file_too_large"


def test_fs_pack_integrates_with_tools_batch_and_output_json():
    _add_pack_to_syspath()
    from blockbus_fs.tools import FSProvider  # type: ignore

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "notes").mkdir()
        (root / "notes" / "a.txt").write_text("A", encoding="utf-8")
        (root / "notes" / "b.txt").write_text("B", encoding="utf-8")

        hub = ToolHub()
        prov = FSProvider(root=str(root))
        hub.add_provider(prov, origin=OriginRef(dist="blockbus-fs", group="blockbus.tools", ep_name="fs"))

        class DummyCtx:
            tools = hub
            tool_profiles = {}

        env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}

        rt._op_tools_batch(
            {
                "calls": [
                    {"id": "a", "name": "fs.read_text", "args": {"path": "notes/a.txt"}},
                    {"id": "b", "name": "fs.read_text", "args": {"path": "notes/b.txt"}},
                ],
                "aggregate": True,
                "set_primary": "aggregate",
            },
            env,
            DummyCtx(),
        )

        # Store aggregate into output.json
        rt._op_output_json({"select": "primary", "overwrite": True}, env, DummyCtx())

        assert env["output"]["json"]["count"] == 2
        # tool results live under items[].result (from tools.batch summary)
        assert env["output"]["json"]["items"][0]["result"]["text"] == "A"
        assert env["output"]["json"]["items"][1]["result"]["text"] == "B"
