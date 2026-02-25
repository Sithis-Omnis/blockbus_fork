from __future__ import annotations

from blockbus.circuit import runtime_execute as rt
from blockbus.message import Message


def test_transduce_extract_to_text_from_tool_result():
    env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}

    m = Message.structured(
        "tool.result/v1",
        {
            "tool_name": "demo",
            "status": "ok",
            "result": {"items": [{"title": "Hello"}]},
        },
    )
    env["_bb"]["last_message"] = m.to_wire()

    out = rt._op_transduce_extract({"path": "payload.structured.result.items[0].title", "as": "data.text/v1"}, env, None)
    assert out["text"] == "Hello"

    wire = env["_bb"].get("last_message")
    m2 = Message.from_wire(wire)
    assert m2.payload.kind == "structured"
    assert getattr(m2.payload.structured, "schema_uri", None) == "data.text/v1"


def test_transduce_extract_to_json_value():
    env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}

    m = Message.structured(
        "tool.result/v1",
        {
            "tool_name": "demo",
            "status": "ok",
            "result": {"items": [{"title": "Hello"}]},
        },
    )
    env["_bb"]["last_message"] = m.to_wire()

    out = rt._op_transduce_extract({"path": "payload.structured.result", "as": "data.json/v1"}, env, None)
    assert out["ok"] is True
    assert out["value"] == {"items": [{"title": "Hello"}]}

    wire = env["_bb"].get("last_message")
    m2 = Message.from_wire(wire)
    assert m2.payload.kind == "structured"
    assert getattr(m2.payload.structured, "schema_uri", None) == "data.json/v1"


def test_output_json_sets_env_and_preserves_primary():
    env = {"_bb": {}, "vars": {}, "trace": [], "output": {"json": {"b": 2}}}

    m = Message.structured("data.json/v1", {"value": {"a": 1}, "ok": True})
    env["_bb"]["last_message"] = m.to_wire()
    before = env["_bb"]["last_message"]

    # overwrite default is False => keep prior
    rt._op_output_json({"select": "primary"}, env, None)
    assert env["output"]["json"] == {"b": 2}
    assert env["_bb"]["last_message"] == before

    # overwrite True => replace
    rt._op_output_json({"select": "primary", "overwrite": True}, env, None)
    assert env["output"]["json"] == {"a": 1}
    assert env["_bb"]["last_message"] == before


def test_transduce_parse_json_failure_emits_error_report_v1():
    env = {"_bb": {}, "vars": {}, "trace": [], "output": {}}
    m = Message.structured("data.text/v1", {"text": "{not json"})
    env["_bb"]["last_message"] = m.to_wire()

    out = rt._op_transduce_parse_json({"on_fail": "error"}, env, None)
    assert out["ok"] is False

    wire = env["_bb"].get("last_message")
    m2 = Message.from_wire(wire)
    assert m2.payload.kind == "structured"
    assert getattr(m2.payload.structured, "schema_uri", None) == "error.report/v1"
    assert getattr(m2.payload.structured, "error_code", "")
