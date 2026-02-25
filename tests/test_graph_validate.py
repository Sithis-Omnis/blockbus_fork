from __future__ import annotations

from pathlib import Path

from blockbus import Project
from blockbus.ir.graph import CognitiveGraph, IRNode, IREdge
from blockbus.ir.validate import validate_graph


def _mk_project(tmp_path: Path):
    pdir = tmp_path / "p"
    return Project.init(pdir, provider="none", model="none")


def test_validate_flags_unknown_op(tmp_path: Path):
    p = _mk_project(tmp_path)

    g = CognitiveGraph()
    g.entry = "n0"
    g.add_node(IRNode("n0", op="nope.missing", params={}))

    issues = validate_graph(p, g, mode="warn", include_suggestions=False)
    assert any(i.code == "E_UNKNOWN_OP" and i.severity == "error" for i in issues)


def test_validate_flags_dangling_edge(tmp_path: Path):
    p = _mk_project(tmp_path)

    g = CognitiveGraph()
    g.entry = "n0"
    g.add_node(IRNode("n0", op="input.user_text", params={"text": "hi"}))
    g.add_edge(IREdge(src="n0", dst="n404"))

    issues = validate_graph(p, g, mode="warn", include_suggestions=False)
    assert any(i.code == "E_EDGE_DANGLING" and i.severity == "error" for i in issues)


def test_validate_warns_on_fanin_without_ingress_join(tmp_path: Path):
    p = _mk_project(tmp_path)

    g = CognitiveGraph()
    g.add_node(IRNode("a", op="input.user_text", params={"text": "a"}))
    g.add_node(IRNode("b", op="input.user_text", params={"text": "b"}))
    g.add_node(IRNode("m", op="prompt.compose", params={"parts": [{"text": "x"}]}))
    g.add_edge(IREdge("a", "m"))
    g.add_edge(IREdge("b", "m"))

    issues = validate_graph(p, g, mode="warn", include_suggestions=False)
    assert any(i.code == "W_FANIN_WITHOUT_INGRESS_JOIN" and i.severity == "warn" for i in issues)


def test_validate_unknown_gate_is_warn_or_error(tmp_path: Path):
    p = _mk_project(tmp_path)

    g = CognitiveGraph()
    g.add_node(IRNode("a", op="input.user_text", params={"text": "a"}))
    g.add_node(IRNode("b", op="output.text", params={}))
    g.add_edge(IREdge("a", "b", gate={"type": "nope.unknown"}))

    issues_warn = validate_graph(p, g, mode="warn", include_suggestions=False)
    assert any(i.code == "W_UNKNOWN_GATE" and i.severity == "warn" for i in issues_warn)

    issues_strict = validate_graph(p, g, mode="strict", include_suggestions=False)
    assert any(i.code == "W_UNKNOWN_GATE" and i.severity == "error" for i in issues_strict)
