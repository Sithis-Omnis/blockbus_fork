from __future__ import annotations

import json

from blockbus.project import Project
from blockbus.circuit import runtime_execute as rt
from blockbus.message import Message


def test_tools_call_exposes_typed_outputs_top_level_keys(tmp_path):
    p = Project.init(tmp_path, provider="none")

    def tool_fn(prompt: str = ""):
        # returns JSON string (common external script pattern)
        return json.dumps({"answer": "ok", "echo": prompt})

    spec = {
        "name": "demo.json_string",
        "outputs": [
            {"name": "out", "schemas": ["demo.out/v1"], "json_string": True},
        ],
    }

    p.tools.register("demo.json_string", tool_fn, spec=spec)

    env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}
    ret = rt._op_tools_call({"name": "demo.json_string", "args": {"prompt": "hi"}}, env, p)

    assert isinstance(ret, dict)
    assert "result" in ret
    assert "message" in ret
    # v22: expose typed output under top-level key "out" (for state-based wiring)
    assert ret.get("out") == {"answer": "ok", "echo": "hi"}


def test_transduce_parse_json_parses_text_message():
    env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}
    m = Message.structured("data.text/v1", {"text": '{"a": 1}'})
    env["_bb"]["last_message"] = m.to_wire()

    out = rt._op_transduce_parse_json({}, env, None)
    assert out["ok"] is True
    assert out["value"] == {"a": 1}

    # primary message should now be data.json/v1
    wire = env["_bb"].get("last_message")
    assert isinstance(wire, dict)
    m2 = Message.from_wire(wire)
    assert m2.payload.kind == "structured"
    assert getattr(m2.payload.structured, "schema_uri", None) == "data.json/v1"
