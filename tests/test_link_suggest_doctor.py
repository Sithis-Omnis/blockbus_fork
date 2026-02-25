from __future__ import annotations

from pathlib import Path

from blockbus.project import Project
from blockbus.ir.graph import CognitiveGraph, IRNode
from blockbus.ir.link_suggest import suggest_links, apply_link_suggestions
from blockbus.ops.spec import OpSpec, OpPort


def test_suggest_and_apply_links_with_transducer_chain(tmp_path: Path):
    # Create a minimal project so builtins/specs are registered.
    Project.init(tmp_path, provider="none", model="none")
    p = Project.load(tmp_path)

    # Register a custom transducer that bridges memory.op/v1 -> data.text/v1.
    def _noop(**_):
        return {}

    p.ops.register(
        "transduce.memory_op_to_text",
        _noop,
        spec=OpSpec(
            name="transduce.memory_op_to_text",
            summary="Test-only transducer: memory.op/v1 -> data.text/v1",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["memory.op/v1"],
                    summary="Accept memory.op/v1",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Emit data.text/v1",
                )
            },
            inferred=False,
        ),
        infer=False,
    )

    g = CognitiveGraph()
    g.add_node(IRNode("n0", op="memory.search", params={}))
    g.add_node(IRNode("n1", op="output.text", params={}))
    g.entry = "n0"

    sugs = suggest_links(p, g, max_chain=1, direct_only=False, limit=200)
    # We should find at least one chain suggestion bridging out->in.
    chain = [s for s in sugs if s.src == "n0" and s.dst == "n1" and s.src_port == "out" and s.chain == ["transduce.memory_op_to_text"]]
    assert chain, f"Expected chain suggestion, got: {sugs[:10]}"

    info = apply_link_suggestions(p, g, chain, max_add=1, add_gates=True, gate_mode="block")
    assert info["applied"] == 1
    # One transducer node inserted + two edges.
    assert info["added_nodes"] == 1
    assert info["added_edges"] == 2
    assert len(g.nodes) == 3
    assert len(g.edges) == 2
