from __future__ import annotations

from blockbus.gates import eval_gate
from blockbus.message import Message


class Sink:
    def __init__(self):
        self.events = []

    def __call__(self, evt):
        self.events.append(evt)


def test_port_contract_warn_allows_on_mismatch_and_emits_event():
    sink = Sink()
    state = {"_bb": {"last_message": Message.structured("data.text/v1", {"text": "hi"}).to_wire(), "event_sink": sink}}

    gate = {
        "type": "port_contract",
        "mode": "warn",
        "dst_accepts": {"kinds": ["structured"], "schemas": ["llm.output/v1"]},
    }

    res = eval_gate(gate, state, ctx=None)
    assert res.allowed is True
    assert any(e.get("type") == "gate.warn.port_contract" for e in sink.events)


def test_port_contract_block_denies_on_mismatch():
    state = {"_bb": {"last_message": Message.structured("data.text/v1", {"text": "hi"}).to_wire()}}
    gate = {
        "type": "port_contract",
        "mode": "block",
        "dst_accepts": {"kinds": ["structured"], "schemas": ["llm.output/v1"]},
    }

    res = eval_gate(gate, state, ctx=None)
    assert res.allowed is False

