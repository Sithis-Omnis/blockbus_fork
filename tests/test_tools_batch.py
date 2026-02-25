from __future__ import annotations

import time
from dataclasses import dataclass

from blockbus.circuit import runtime_execute as rt
from blockbus.tools import ToolHub
from blockbus.message import Message


@dataclass
class DummyCtx:
    tools: ToolHub
    tool_profiles: dict


def _mk_env():
    return {"_bb": {}, "vars": {}, "trace": [], "output": {}}


def test_tools_batch_aggregate_sequential_traces_per_item():
    hub = ToolHub()
    hub.register("echo", lambda x: {"x": x})
    ctx = DummyCtx(tools=hub, tool_profiles={})
    env = _mk_env()

    out = rt._op_tools_batch(
        {
            "calls": [
                {"id": "a", "name": "echo", "args": {"x": 1}},
                {"id": "b", "name": "echo", "args": {"x": 2}},
            ],
            "mode": "sequential",
            "aggregate": True,
            "emit_per_item": True,
            "set_primary": "aggregate",
        },
        env,
        ctx,
    )

    assert out["ok"] is True
    assert out["count"] == 2
    assert [it["id"] for it in out["items"]] == ["a", "b"]
    assert out["items"][0]["result"] == {"x": 1}

    # Aggregate is primary
    m = Message.from_wire(env["_bb"]["last_message"])
    assert m.payload.kind == "structured"
    assert getattr(m.payload.structured, "schema_uri", None) == "data.json/v1"

    # Per-item results are traced on out.result.<id>
    byp = env["_bb"].get("last_by_port")
    assert isinstance(byp, dict)
    assert "out.result.a" in byp
    assert "out.result.b" in byp


def test_tools_batch_stop_on_error_truncates():
    called = []

    def echo(x):
        called.append(("echo", x))
        return {"x": x}

    def fail():
        called.append(("fail", None))
        raise RuntimeError("boom")

    hub = ToolHub()
    hub.register("echo", echo)
    hub.register("fail", fail)
    ctx = DummyCtx(tools=hub, tool_profiles={})
    env = _mk_env()

    out = rt._op_tools_batch(
        {
            "calls": [
                {"name": "echo", "args": {"x": 1}},
                {"name": "fail", "args": {}},
                {"name": "echo", "args": {"x": 3}},
            ],
            "stop_on_error": True,
        },
        env,
        ctx,
    )

    assert out["count"] == 2
    assert out["ok"] is False
    assert called == [("echo", 1), ("fail", None)]


def test_tools_batch_parallel_preserves_input_order():
    hub = ToolHub()

    def sleeper(x, ms):
        time.sleep(ms / 1000.0)
        return {"x": x}

    hub.register("sleep", sleeper)
    ctx = DummyCtx(tools=hub, tool_profiles={})
    env = _mk_env()

    out = rt._op_tools_batch(
        {
            "calls": [
                {"id": "slow", "name": "sleep", "args": {"x": 1, "ms": 150}},
                {"id": "fast", "name": "sleep", "args": {"x": 2, "ms": 0}},
            ],
            "mode": "parallel",
            "parallel": 2,
        },
        env,
        ctx,
    )

    assert [it["id"] for it in out["items"]] == ["slow", "fast"]
    assert out["items"][0]["result"] == {"x": 1}
    assert out["items"][1]["result"] == {"x": 2}


def test_tools_batch_integration_with_output_json():
    hub = ToolHub()
    hub.register("echo", lambda x: {"x": x})
    ctx = DummyCtx(tools=hub, tool_profiles={})
    env = _mk_env()

    rt._op_tools_batch(
        {
            "calls": [
                {"name": "echo", "args": {"x": 7}},
            ],
            "aggregate": True,
            "set_primary": "aggregate",
        },
        env,
        ctx,
    )

    # output.json reads primary (data.json/v1) and stores value.
    rt._op_output_json({"select": "primary", "overwrite": True}, env, ctx)
    assert env["output"]["json"]["items"][0]["result"] == {"x": 7}
