import asyncio
from blockbus.core.kernel import RuntimeKernel
from blockbus.ir.graph import CognitiveGraph, IRNode, IREdge

def test_kernel_stepping():
    g = CognitiveGraph()
    g.add_node(IRNode("n1", "noop"))
    g.add_node(IRNode("n2", "noop"))
    g.add_edge(IREdge("n1", "n2"))
    g.entry = "n1"

    kernel = RuntimeKernel()

    def mock_exec(node, state, ctx):
        return {"ok": True}

    st, frontier = kernel.prepare(g)
    assert frontier.queue == ["n1"]
    assert not frontier.finished

    ok = kernel.step(g, frontier, st, None, mock_exec)
    assert ok
    assert frontier.queue == ["n2"]
    assert not frontier.finished

    ok = kernel.step(g, frontier, st, None, mock_exec)
    assert ok
    assert frontier.queue == []
    assert frontier.finished

def test_kernel_stepping_all_strategy():
    g = CognitiveGraph()
    g.add_node(IRNode("n1", "noop"))
    g.add_node(IRNode("n2", "noop"))
    g.add_node(IRNode("n3", "noop"))
    g.add_edge(IREdge("n1", "n2"))
    g.add_edge(IREdge("n1", "n3"))
    g.entry = "n1"

    kernel = RuntimeKernel(edge_strategy="all")

    def mock_exec(node, state, ctx):
        return {"ok": True}

    st, frontier = kernel.prepare(g)
    assert frontier.queue == ["n1"]

    kernel.step(g, frontier, st, None, mock_exec)
    assert len(frontier.queue) == 2
    assert "n2" in frontier.queue
    assert "n3" in frontier.queue
