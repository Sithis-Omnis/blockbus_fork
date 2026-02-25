from __future__ import annotations

from dataclasses import dataclass

from blockbus.message import Message
from blockbus.repair.engine import RepairEngine


class DummyLLM:
    def __init__(self, reply: str):
        self.reply = reply
        self.last_prompt = None

    def complete(self, prompt: str, *, max_tokens: int, temperature: float, json_mode: bool = False):
        self.last_prompt = prompt
        return {"text": self.reply}


@dataclass
class DummyCtx:
    llm: object
    repair_max_input_chars: int = 2000


def test_llm_repair_preserves_privacy_and_meta():
    llm = DummyLLM('{"text": "hello"}')
    ctx = DummyCtx(llm=llm)

    m = Message.text("{\"text\": \"x\"}")
    # set some privacy/epistemic fields to ensure no crash and preservation
    m.privacy.scope = "private:chat"
    m.epistemic.mode = "fact"

    eng = RepairEngine(enable_llm=True)
    rr = eng.repair(
        m,
        expected_kinds=["structured"],
        expected_schemas=["data.text/v1"],
        mode="llm",
        ctx=ctx,
        state={"_bb": {}},
    )

    assert rr.ok
    assert rr.message is not None
    assert rr.message.privacy.scope == "private:chat"
    assert rr.message.epistemic.mode == "fact"
    assert rr.message.payload.kind == "structured"

