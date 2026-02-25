from __future__ import annotations

from pathlib import Path

from blockbus.project import Project
from blockbus.ir.graph import CognitiveGraph, IRNode
from blockbus.ir.link_suggest import suggest_links, apply_link_suggestions
from blockbus.ops.spec import OpSpec, OpPort


def test_link_suggest_prefers_extract_for_data_json(tmp_path: Path):
    Project.init(tmp_path, provider="none", model="none")
    p = Project.load(tmp_path)

    # Destination expects a JSON view only.
    def _noop(params, env, ctx):
        return {}

    p.ops.register(
        "test.sink_json_only",
        _noop,
        spec=OpSpec(
            name="test.sink_json_only",
            summary="Test-only sink that expects data.json/v1",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Accept data.json/v1",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Pass-through",
                )
            },
            inferred=False,
        ),
        infer=False,
    )

    g = CognitiveGraph()
    # tools.call exposes wrapper output on out.result (tool.result/v1)
    g.add_node(IRNode("n0", op="tools.call", params={"name": "echo", "args": {"x": 1}}))
    g.add_node(IRNode("n1", op="test.sink_json_only", params={}))
    g.entry = "n0"

    sugs = suggest_links(p, g, max_chain=1, direct_only=False, limit=50)
    cands = [s for s in sugs if s.src == "n0" and s.dst == "n1"]
    assert cands, f"Expected suggestions, got: {sugs[:10]}"

    best = sorted(cands, key=lambda s: s.score, reverse=True)[0]
    assert best.chain == ["transduce.extract"], f"Expected transduce.extract, got: {best.chain}"
    assert "Prefer transduce.extract" in best.reason or "transduce.extract" in best.reason
    assert "data.json/v1" in best.reason


def test_apply_link_suggestions_no_gate_autowire_and_summary(tmp_path: Path):
    Project.init(tmp_path, provider="none", model="none")
    p = Project.load(tmp_path)

    def _noop(params, env, ctx):
        return {}

    p.ops.register(
        "test.sink_json_only",
        _noop,
        spec=OpSpec(
            name="test.sink_json_only",
            summary="Test-only sink that expects data.json/v1",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Accept data.json/v1",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Pass-through",
                )
            },
            inferred=False,
        ),
        infer=False,
    )

    g = CognitiveGraph()
    g.add_node(IRNode("n0", op="tools.call", params={"name": "echo", "args": {"x": 1}}))
    g.add_node(IRNode("n1", op="test.sink_json_only", params={}))
    g.entry = "n0"

    sugs = suggest_links(p, g, max_chain=1, direct_only=False, limit=50)
    cands = [s for s in sugs if s.src == "n0" and s.dst == "n1"]
    assert cands
    sug = sorted(cands, key=lambda s: s.score, reverse=True)[0]

    info = apply_link_suggestions(p, g, [sug], max_add=1, add_gates=False)
    assert info["applied"] == 1
    assert info["added_nodes"] == 1
    assert info["added_edges"] == 2
    assert isinstance(info.get("created_nodes"), list) and len(info["created_nodes"]) == 1
    assert isinstance(info.get("created_edges"), list) and len(info["created_edges"]) == 2

    mid_id = info["created_nodes"][0]["id"]
    mid = g.nodes[mid_id]
    assert mid.op == "transduce.extract"
    # No-gate mode must autowire the first transducer to read from out.result.
    assert mid.params.get("input") == "out.result"
    # When used to satisfy data.json/v1, extract must be configured accordingly.
    assert mid.params.get("as") == "data.json/v1"
