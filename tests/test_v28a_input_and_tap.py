from __future__ import annotations

from blockbus.circuit.runtime_execute import BUILTIN_OPS
from blockbus.message import Message


def test_input_user_text_sets_state_and_traces_primary_message():
    env: dict = {}
    op = BUILTIN_OPS["input.user_text"]

    ret = op({"text": "hello"}, env, {})

    assert env.get("input", {}).get("text") == "hello"
    assert "_bb" in env and isinstance(env["_bb"], dict)
    wire = env["_bb"].get("last_message")
    assert isinstance(wire, dict)

    msg = Message.from_wire(wire)
    assert msg.payload.kind == "structured"
    assert msg.payload.structured is not None
    assert getattr(msg.payload.structured, "schema_uri", None) == "data.text/v1"

    payload = msg.payload.structured.model_dump(by_alias=True, exclude_none=True)
    assert payload.get("text") == "hello"

    assert ret.get("text") == "hello"


def test_debug_tap_is_pass_through_and_emits_event():
    events = []

    # Seed a primary message
    env: dict = {"_bb": {"event_sink": events.append}}
    seed = Message.structured("data.text/v1", {"text": "seed"})
    wire = seed.to_wire()
    env["_bb"]["last_message"] = wire
    env["_bb"]["primary_port"] = "out"
    env["_bb"]["last_by_port"] = {"out": wire}
    env["_bb"]["last_messages"] = [wire]

    op = BUILTIN_OPS["debug.tap"]
    ret = op({"label": "check", "select": "primary", "show": "text"}, env, {})

    # pass-through guarantee
    assert env["_bb"]["last_message"] == wire
    assert env["_bb"].get("primary_port") == "out"

    tap = ret.get("tap")
    assert isinstance(tap, dict)
    assert tap.get("label") == "check"
    assert tap.get("excerpt") == "seed"

    assert env.get("debug", {}).get("taps"), "expected taps list"

    # One debug.tap event should be emitted (kernel.message may also exist in other flows)
    assert any(e.get("type") == "debug.tap" and e.get("label") == "check" for e in events)
