from __future__ import annotations

import json
from pathlib import Path

import pytest

from blockbus import Project, Builder, run_graph


def test_project_load_is_lazy_about_llm_adapters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Loading a project must not instantiate LLM adapters.

    This is critical because some adapters require optional extras (e.g. openai).
    Users should be able to `blockbus init` and inspect/doctor a project without
    having those extras installed.
    """
    # Create a project config that would normally use OpenAI.
    pdir = tmp_path / "p"
    Project.init(pdir, provider="openai", model="gpt-4.1-mini")
    # Patch the adapter constructor to explode if called.
    import blockbus.project as project_mod

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError("boom")

    monkeypatch.setattr(project_mod, "OpenAIAdapter", Boom)
    # Must still load successfully (no adapter instantiation at load time).
    p = Project.load(pdir)
    assert p is not None
    # But calling get_llm should now raise (because adapter would be constructed).
    with pytest.raises(RuntimeError):
        p.get_llm("main")


def test_pure_api_run_graph_with_events_and_messages(tmp_path: Path):
    """Pure library usage: build an IR graph in Python and execute it."""
    pdir = tmp_path / "p"
    p = Project.init(pdir, provider="none", model="none")

    # Register a local tool for tools.call.
    p.tools.register("echo", lambda text="": {"echo": text})

    b = Builder(name="api_test")
    n1 = b.op("tools.call", name="echo", args={"text": "hello"})
    n2 = b.op("prompt.compose", parts=[{"text": "result={{vars.tool_result.echo}}"}], out={"text": "output.text"})
    n3 = b.op("output.text")
    b.edge(n1, n2)
    b.edge(n2, n3)
    g = b.build()

    events = []
    state = run_graph(p, g, input_text="ignored", event_sink=events.append)

    assert state["output"]["text"].startswith("result=")
    # We should have at least one kernel.message event from tools.call tracing.
    msg_events = [e for e in events if e.get("type") == "kernel.message"]
    assert msg_events, f"expected kernel.message events, got: {events[:5]}"
    # Validate wire envelope structure.
    wire = msg_events[-1]["message"]
    assert "core" in wire
    core = wire["core"]
    assert "payload" in core
    payload = core["payload"]
    assert payload.get("kind") == "structured"
    structured = payload.get("structured") or {}
    assert "schema" in structured  # alias JSON (not schema_uri)


def test_builtin_ops_specs_are_discoverable(tmp_path: Path):
    pdir = tmp_path / "p"
    p = Project.init(pdir, provider="none", model="none")
    meta = p.ops.get_meta("tools.call")
    assert meta is not None
    assert meta.spec is not None
    assert "out" in (meta.spec.out_ports or {})
