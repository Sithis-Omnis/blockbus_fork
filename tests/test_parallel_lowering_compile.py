from blockbus.circuit.loader import CircuitSpec
from blockbus.circuit.compile import compile_circuit


def test_compile_eliminates_flow_parallel_and_fanin():
    spec = CircuitSpec(
        version=1,
        steps=[
            {"input.normalize": {}},
            {
                "flow.parallel": {
                    "mode": "threads",
                    "branches": {
                        "A": {"steps": [{"debug.tap": {"label": "A"}}], "export": {"vars.x": "vars.from_A"}},
                        "B": {"steps": [{"debug.tap": {"label": "B"}}], "export": {"vars.y": "vars.from_B"}},
                    },
                }
            },
            {
                "flow.fanin": {
                    "from": "vars.parallel",
                    "select": [
                        {"branch": "A", "path": "vars.x", "into": "vars.a"},
                        {"branch": "B", "path": "vars.y", "into": "vars.b"},
                    ],
                }
            },
            {"output.text": {}},
        ],
    )

    g = compile_circuit(spec)
    ops = [n.op for n in g.nodes.values()]

    assert "flow.parallel" not in ops
    assert "flow.fanin" not in ops

    # Structural lowering should be visible in IR
    assert any(op == "kernel.parallel_init" for op in ops)
    assert any(op == "kernel.parallel_commit" for op in ops)
    assert any(op == "kernel.fanin" for op in ops)
