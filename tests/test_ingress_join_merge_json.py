from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from blockbus.project import Project, LLMProfile, MemoryConfig
from blockbus.ir.graph import CognitiveGraph, IRNode, IREdge
from blockbus.core.kernel import RuntimeKernel
from blockbus.circuit.runtime_execute import exec_ir_node, normalize_input
from blockbus.message import Message


def test_ingress_join_merge_json_fanin():
    with TemporaryDirectory() as td:
        root = Path(td)
        llm = LLMProfile(provider="none", model="none", base_url="", api_key_env="", temperature=0.0, max_output_tokens=0)
        mem = MemoryConfig(backend="sqlite", db_path=str(root / "blockbus.db"))
        p = Project(root, llm, mem)

        def emit_json(params, _env, _ctx):
            v = params.get("value")
            return Message.structured("data.json/v1", {"value": v, "ok": True})

        p.ops.register("test.emit_json", emit_json, infer=False)

        g = CognitiveGraph()
        g.entry = "n0"
        g.add_node(IRNode(node_id="n0", op="input.normalize", params={}))
        g.add_node(IRNode(node_id="n1", op="test.emit_json", params={"value": {"a": 1}}))
        g.add_node(IRNode(node_id="n2", op="test.emit_json", params={"value": {"b": 2}}))
        g.add_node(IRNode(node_id="n3", op="ingress.merge_json", params={"group": "mergej", "mode": "dict", "set_output": True, "clear": True}))
        g.add_node(IRNode(node_id="n4", op="output.json", params={}))

        g.add_edge(IREdge(src="n0", dst="n1"))
        g.add_edge(IREdge(src="n0", dst="n2"))

        join_a = {"type": "ingress.join", "group": "mergej", "slot": "a", "require": ["a", "b"], "input": "out"}
        join_b = {"type": "ingress.join", "group": "mergej", "slot": "b", "require": ["a", "b"], "input": "out"}
        g.add_edge(IREdge(src="n1", dst="n3", gate=join_a, src_port="out", dst_port="in"))
        g.add_edge(IREdge(src="n2", dst="n3", gate=join_b, src_port="out", dst_port="in"))

        g.add_edge(IREdge(src="n3", dst="n4"))

        env = {"_bb": {}, "vars": {}, "memory": {}, "llm": {}, "output": {}, "trace": [], "input": {"text": "X"}}
        normalize_input(env)

        kernel = RuntimeKernel(eval_edge=lambda expr, st: True, edge_strategy="all")
        kernel.run(g, env=env, ctx=p, execute_node=exec_ir_node)

        assert env.get("output", {}).get("json") == {"a": 1, "b": 2}

        ingress = (env.get("_bb") or {}).get("ingress")
        assert not ingress or "mergej" not in ingress
