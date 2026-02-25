from __future__ import annotations

from dataclasses import dataclass

from blockbus.circuit.runtime_execute import _op_llm_chat, _op_llm_prompt
from blockbus.project import LLMProfile


class DummyLLM:
    def __init__(self):
        self.last_chat = None
        self.last_complete = None

    def chat(self, messages, *, max_tokens: int, temperature: float, json_mode: bool = False):
        self.last_chat = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "json_mode": json_mode,
        }
        return {"text": "OK"}

    def complete(self, prompt: str, *, max_tokens: int, temperature: float, json_mode: bool = False):
        self.last_complete = {
            "prompt": prompt,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "json_mode": json_mode,
        }
        return {"text": "DONE"}


@dataclass
class DummyCtx:
    llm_profiles: dict
    llm_default_profile: str = "main"
    llm: object | None = None


def _mk_env():
    return {"input": {"text": "hello"}, "_bb": {}, "trace": [], "vars": {}, "output": {}}


def test_llm_chat_injects_profile_system_in_convenience_mode():
    prof = LLMProfile(provider="none", model="", system="SYS", json_mode_default=True)
    ctx = DummyCtx(llm_profiles={"main": prof}, llm_default_profile="main", llm=DummyLLM())
    env = _mk_env()

    _op_llm_chat({"user": "$input.text", "profile": "main"}, env, ctx)

    assert ctx.llm.last_chat is not None
    msgs = ctx.llm.last_chat["messages"]
    assert msgs[0]["role"] == "system"
    assert msgs[0]["content"] == "SYS"
    assert msgs[-1]["role"] == "user"
    assert msgs[-1]["content"] == "hello"
    assert ctx.llm.last_chat["json_mode"] is True


def test_llm_chat_does_not_override_explicit_system():
    prof = LLMProfile(provider="none", model="", system="SYS")
    ctx = DummyCtx(llm_profiles={"main": prof}, llm_default_profile="main", llm=DummyLLM())
    env = _mk_env()

    _op_llm_chat({"system": "OVERRIDE", "user": "$input.text", "profile": "main"}, env, ctx)

    msgs = ctx.llm.last_chat["messages"]
    assert msgs[0]["content"] == "OVERRIDE"


def test_llm_chat_does_not_inject_when_messages_provided():
    prof = LLMProfile(provider="none", model="", system="SYS")
    ctx = DummyCtx(llm_profiles={"main": prof}, llm_default_profile="main", llm=DummyLLM())
    env = _mk_env()

    _op_llm_chat({"messages": [{"role": "user", "content": "X"}], "profile": "main"}, env, ctx)

    msgs = ctx.llm.last_chat["messages"]
    assert len(msgs) == 1
    assert msgs[0]["content"] == "X"


def test_llm_prompt_uses_profile_json_mode_default_when_absent():
    prof = LLMProfile(provider="none", model="", json_mode_default=True)
    ctx = DummyCtx(llm_profiles={"main": prof}, llm_default_profile="main", llm=DummyLLM())
    env = _mk_env()

    _op_llm_prompt({"template": "Hello", "profile": "main"}, env, ctx)

    assert ctx.llm.last_complete is not None
    assert ctx.llm.last_complete["json_mode"] is True

