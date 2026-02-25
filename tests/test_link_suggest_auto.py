from blockbus.ir.link_suggest import suggest_links, _schemas_for_out_port, _schemas_for_in_port
from blockbus.ir.graph import CognitiveGraph, IRNode
from blockbus.project import Project
from blockbus.ops import GLOBAL_OPS

def test_link_suggest_auto_mapping(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    p = Project.init(root)

    # Ensure builtins are registered
    from blockbus.ops.builtins import register_builtin_ops
    register_builtin_ops(p.ops)

    n1 = IRNode("n1", "input.normalize")
    # Manually register n2 to ensure schemas are found
    from blockbus.ops.spec import OpSpec, OpPort
    p.ops.register("mock.text", lambda p,e,c: {}, spec=OpSpec(
        name="mock.text",
        in_ports={"in": OpPort(name="in", direction="in", schemas=["data.text/v1"])}
    ))
    n2 = IRNode("n2", "mock.text")

    g = CognitiveGraph()
    g.add_node(n1)
    g.add_node(n2)

    sugs = suggest_links(p, g)
    auto_sug = [s for s in sugs if "Auto-wire" in s.reason]
    assert len(auto_sug) > 0
    assert "transduce.extract" in auto_sug[0].reason

def test_link_suggest_auto_mapping_user_text(tmp_path):
    root = tmp_path / "proj2"
    root.mkdir()
    p = Project.init(root)
    from blockbus.ops.builtins import register_builtin_ops
    register_builtin_ops(p.ops)

    n1 = IRNode("n1", "input.user_text")
    from blockbus.ops.spec import OpSpec, OpPort
    p.ops.register("mock.text", lambda p,e,c: {}, spec=OpSpec(
        name="mock.text",
        in_ports={"in": OpPort(name="in", direction="in", schemas=["data.text/v1"])}
    ))
    n2 = IRNode("n2", "mock.text")

    g = CognitiveGraph()
    g.add_node(n1)
    g.add_node(n2)

    sugs = suggest_links(p, g)
    auto_sug = [s for s in sugs if "Auto-wire" in s.reason]
    assert len(auto_sug) > 0
