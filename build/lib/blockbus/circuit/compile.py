from __future__ import annotations

"""Compile CircuitSpec (YAML DSL) into vendor-neutral IR.

This module is the **Regime-1 compiler**: it lowers the user-facing Circuit DSL
into a vendor-neutral execution graph (CognitiveGraph).

Design target (A: lowering to a real graph)
-----------------------------------------
Control-flow constructs in the DSL (flow.*) should not be interpreted by the
runner at runtime. Instead, they are *lowered at compile-time* into:
- standard nodes (business ops)
- structural nodes (kernel.*) for bookkeeping (loop counters, foreach state)
- conditional edges evaluated by the host (safe_eval)

Notes
-----
- This compiler currently lowers: flow.if, flow.while, flow.until, flow.repeat,
  flow.foreach.
- flow.parallel / flow.fanin are lowered into explicit IR using tiny kernel.* structural ops.
  Non-deterministic schedulers are intentionally not part of the core runtime; `mode: threads`
  is accepted but executed deterministically (sequential branches with isolated snapshots).
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from ..ir.graph import CognitiveGraph, IRNode, IREdge
from .loader import CircuitSpec


@dataclass
class _CompileCtx:
    counter: int = 0

    def nid(self, prefix: str = "n") -> str:
        out = f"{prefix}{self.counter}"
        self.counter += 1
        return out


def compile_circuit(spec: CircuitSpec) -> CognitiveGraph:
    steps = getattr(spec, "steps", None)
    if not steps:
        return CognitiveGraph()

    g = CognitiveGraph()
    cx = _CompileCtx(counter=0)

    entry, _exit = _compile_seq(g, cx, steps)
    g.entry = entry
    try:
        setattr(g, "entries", [g.entry])
    except Exception:
        pass
    return g


def _compile_seq(g: CognitiveGraph, cx: _CompileCtx, steps: List[Any]) -> Tuple[str, str]:
    """Compile a sequence of DSL steps into a connected subgraph.

    Returns (entry_node_id, exit_node_id).
    """
    if not steps:
        n = IRNode(node_id=cx.nid("k"), op="kernel.noop", params={"kind": "empty"})
        g.add_node(n)
        return n.node_id, n.node_id

    seq_entry: Optional[str] = None
    prev_exit: Optional[str] = None

    for i, st in enumerate(steps):
        sub_entry, sub_exit = _compile_step(g, cx, st, idx=i)
        if seq_entry is None:
            seq_entry = sub_entry
        if prev_exit is not None:
            g.add_edge(IREdge(src=prev_exit, dst=sub_entry))
        prev_exit = sub_exit

    assert seq_entry is not None and prev_exit is not None
    return seq_entry, prev_exit


def _compile_step(g: CognitiveGraph, cx: _CompileCtx, step: Any, *, idx: int) -> Tuple[str, str]:
    if not isinstance(step, dict) or len(step) != 1:
        raise ValueError(f"Invalid step at index {idx}: {step}")
    op, params = next(iter(step.items()))
    op = str(op)
    params = params or {}

    # Lower selected flow.* constructs into a real graph.
    if op == "flow.if":
        return _lower_if(g, cx, params)
    if op in ("flow.while", "flow.until"):
        return _lower_while(g, cx, op, params)
    if op == "flow.repeat":
        return _lower_repeat(g, cx, params)
    if op == "flow.foreach":
        return _lower_foreach(g, cx, params)

    if op == "flow.parallel":
        return _lower_parallel(g, cx, params)
    if op == "flow.fanin":
        return _lower_fanin(g, cx, params)

    # Default: one node.
    n = IRNode(node_id=cx.nid("n"), op=op, params=params)
    g.add_node(n)
    return n.node_id, n.node_id



def _lower_parallel(g: CognitiveGraph, cx: _CompileCtx, params: Dict[str, Any]) -> Tuple[str, str]:
    """Lower `flow.parallel` into explicit IR using tiny structural kernel.* ops.

    Deterministic strategy:
    - kernel.parallel_init: capture parent snapshot + initialize parallel context
    - for each branch (stable order by name):
        - kernel.parallel_branch_enter (swap env to isolated snapshot)
        - branch steps (compiled normally; other flow.* are already lowered)
        - kernel.parallel_branch_exit (capture branch env + exports; restore parent snapshot)
    - kernel.parallel_commit: write vars.parallel and apply merged exports into parent env

    Note: `mode: threads` is accepted for DSL compatibility but executed deterministically.
    """
    branches = params.get("branches", {}) or {}
    if not isinstance(branches, dict) or not branches:
        n = IRNode(node_id=cx.nid("k"), op="kernel.noop", params={"kind": "empty-parallel"})
        g.add_node(n)
        return n.node_id, n.node_id

    mode = str(params.get("mode", "sequential") or "sequential")
    try:
        max_workers = int(params.get("max_workers")) if params.get("max_workers") is not None else None
    except Exception:
        max_workers = None

    def _parse_branch(v) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
        if isinstance(v, list):
            return list(v), {}
        if isinstance(v, dict):
            st = v.get("steps", []) or []
            ex = v.get("export", {}) or {}
            if not isinstance(st, list):
                raise ValueError("flow.parallel branch.steps must be list")
            if not isinstance(ex, dict):
                raise ValueError("flow.parallel branch.export must be dict")
            return list(st), {str(k): str(val) for k, val in ex.items()}
        raise ValueError("flow.parallel branch must be list or mapping")

    branch_names = sorted([str(k) for k in branches.keys()])

    init = IRNode(
        node_id=cx.nid("k"),
        op="kernel.parallel_init",
        params={"branches": branch_names, "requested_mode": mode, "max_workers": max_workers},
    )
    g.add_node(init)

    prev_exit = init.node_id

    for bname in branch_names:
        steps, export_map = _parse_branch(branches.get(bname))
        enter = IRNode(node_id=cx.nid("k"), op="kernel.parallel_branch_enter", params={"branch": bname})
        g.add_node(enter)
        g.add_edge(IREdge(src=prev_exit, dst=enter.node_id))

        b_entry, b_exit = _compile_seq(g, cx, list(steps))
        g.add_edge(IREdge(src=enter.node_id, dst=b_entry))

        ex = IRNode(
            node_id=cx.nid("k"),
            op="kernel.parallel_branch_exit",
            params={"branch": bname, "export": export_map},
        )
        g.add_node(ex)
        g.add_edge(IREdge(src=b_exit, dst=ex.node_id))
        prev_exit = ex.node_id

    commit = IRNode(node_id=cx.nid("k"), op="kernel.parallel_commit", params={})
    g.add_node(commit)
    g.add_edge(IREdge(src=prev_exit, dst=commit.node_id))
    return init.node_id, commit.node_id


def _lower_fanin(g: CognitiveGraph, cx: _CompileCtx, params: Dict[str, Any]) -> Tuple[str, str]:
    """Lower `flow.fanin` into a tiny structural kernel op (kernel.fanin)."""
    n = IRNode(node_id=cx.nid("k"), op="kernel.fanin", params=params or {})
    g.add_node(n)
    return n.node_id, n.node_id



def _lower_if(g: CognitiveGraph, cx: _CompileCtx, params: Dict[str, Any]) -> Tuple[str, str]:
    cond = str(params.get("cond", "False"))
    then_steps = params.get("then", []) or []
    else_steps = params.get("else", []) or []

    branch = IRNode(node_id=cx.nid("k"), op="kernel.branch", params={"cond": cond})
    g.add_node(branch)

    then_entry, then_exit = _compile_seq(g, cx, list(then_steps))
    else_entry, else_exit = _compile_seq(g, cx, list(else_steps))

    join = IRNode(node_id=cx.nid("k"), op="kernel.join", params={"kind": "if"})
    g.add_node(join)

    # Edge conditions are evaluated by the host (safe_eval).
    g.add_edge(IREdge(src=branch.node_id, dst=then_entry, when=cond))
    g.add_edge(IREdge(src=branch.node_id, dst=else_entry, when=f"not ({cond})"))
    g.add_edge(IREdge(src=then_exit, dst=join.node_id))
    g.add_edge(IREdge(src=else_exit, dst=join.node_id))
    return branch.node_id, join.node_id


def _lower_while(g: CognitiveGraph, cx: _CompileCtx, op: str, params: Dict[str, Any]) -> Tuple[str, str]:
    cond = str(params.get("cond", "False"))
    max_iter = params.get("max_iter", 10)
    body = params.get("do", []) or []

    setup = IRNode(node_id=cx.nid("k"), op="kernel.loop_setup", params={"max_iter": max_iter})
    g.add_node(setup)

    head = IRNode(node_id=cx.nid("k"), op="kernel.loop_head", params={"kind": op, "cond": cond})
    g.add_node(head)

    body_entry, body_exit = _compile_seq(g, cx, list(body))
    inc = IRNode(node_id=cx.nid("k"), op="kernel.loop_inc", params={})
    g.add_node(inc)

    after = IRNode(node_id=cx.nid("k"), op="kernel.join", params={"kind": op})
    g.add_node(after)

    # Continue condition (bounded by max_iter).
    if op == "flow.until":
        cont_expr = f"(vars.loop_i < vars.__bb_loop_max) and (not ({cond}))"
    else:
        cont_expr = f"(vars.loop_i < vars.__bb_loop_max) and ({cond})"

    g.add_edge(IREdge(src=setup.node_id, dst=head.node_id))
    g.add_edge(IREdge(src=head.node_id, dst=body_entry, when=cont_expr))
    g.add_edge(IREdge(src=head.node_id, dst=after.node_id, when=f"not ({cont_expr})"))
    g.add_edge(IREdge(src=body_exit, dst=inc.node_id))
    g.add_edge(IREdge(src=inc.node_id, dst=head.node_id))
    return setup.node_id, after.node_id


def _lower_repeat(g: CognitiveGraph, cx: _CompileCtx, params: Dict[str, Any]) -> Tuple[str, str]:
    times = params.get("times", 1)
    body = params.get("do", []) or []

    setup = IRNode(node_id=cx.nid("k"), op="kernel.repeat_setup", params={"times": times})
    g.add_node(setup)
    head = IRNode(node_id=cx.nid("k"), op="kernel.loop_head", params={"kind": "repeat"})
    g.add_node(head)
    body_entry, body_exit = _compile_seq(g, cx, list(body))
    inc = IRNode(node_id=cx.nid("k"), op="kernel.loop_inc", params={})
    g.add_node(inc)
    after = IRNode(node_id=cx.nid("k"), op="kernel.join", params={"kind": "repeat"})
    g.add_node(after)

    cont_expr = "(vars.loop_i < vars.__bb_repeat_n)"

    g.add_edge(IREdge(src=setup.node_id, dst=head.node_id))
    g.add_edge(IREdge(src=head.node_id, dst=body_entry, when=cont_expr))
    g.add_edge(IREdge(src=head.node_id, dst=after.node_id, when=f"not ({cont_expr})"))
    g.add_edge(IREdge(src=body_exit, dst=inc.node_id))
    g.add_edge(IREdge(src=inc.node_id, dst=head.node_id))
    return setup.node_id, after.node_id


def _lower_foreach(g: CognitiveGraph, cx: _CompileCtx, params: Dict[str, Any]) -> Tuple[str, str]:
    over = params.get("over")
    as_name = str(params.get("as", "item"))
    body = params.get("do", []) or []

    setup = IRNode(node_id=cx.nid("k"), op="kernel.foreach_setup", params={"over": over, "as": as_name})
    g.add_node(setup)

    head = IRNode(node_id=cx.nid("k"), op="kernel.loop_head", params={"kind": "foreach", "as": as_name})
    g.add_node(head)

    body_entry, body_exit = _compile_seq(g, cx, list(body))
    nxt = IRNode(node_id=cx.nid("k"), op="kernel.foreach_next", params={"as": as_name})
    g.add_node(nxt)
    after = IRNode(node_id=cx.nid("k"), op="kernel.join", params={"kind": "foreach"})
    g.add_node(after)

    cont_expr = "(vars.loop_i < vars.__bb_foreach_len)"
    g.add_edge(IREdge(src=setup.node_id, dst=head.node_id))
    g.add_edge(IREdge(src=head.node_id, dst=body_entry, when=cont_expr))
    g.add_edge(IREdge(src=head.node_id, dst=after.node_id, when=f"not ({cont_expr})"))
    g.add_edge(IREdge(src=body_exit, dst=nxt.node_id))
    g.add_edge(IREdge(src=nxt.node_id, dst=head.node_id))
    return setup.node_id, after.node_id


# --- Regime-2 safety: lower any remaining flow.parallel / flow.fanin nodes in an IR graph ---

def lower_flow_nodes_in_graph(graph: CognitiveGraph) -> CognitiveGraph:
    """Best-effort lowering pass for IR graphs that still contain flow.* composite nodes.

    Regime 1 (YAML) uses compile-time lowering, but Regime 2 (code-first / UI-imported)
    graphs may still contain legacy `flow.parallel` / `flow.fanin` nodes. This helper
    lowers them into explicit kernel.* structural nodes so runtime never interprets
    composite flow.* ops.

    The pass is conservative and only targets:
    - flow.parallel -> kernel.parallel_* chain (deterministic sequential branches)
    - flow.fanin    -> kernel.fanin
    """
    if graph is None:
        return graph

    existing_ids = set(getattr(graph, "nodes", {}).keys()) if hasattr(graph, "nodes") else set()

    class _SpliceCtx(_CompileCtx):
        def nid(self, prefix: str = "n") -> str:  # type: ignore[override]
            while True:
                out = f"{prefix}{self.counter}"
                self.counter += 1
                if out not in existing_ids:
                    existing_ids.add(out)
                    return out

    cx = _SpliceCtx(counter=0)

    # 1) flow.fanin -> kernel.fanin (in-place rename; stable node_id)
    for nid, n in list(getattr(graph, "nodes", {}).items()):
        op = str(getattr(n, "op", "") or "")
        if op == "flow.fanin":
            try:
                n.op = "kernel.fanin"
            except Exception:
                graph.nodes[nid] = IRNode(node_id=nid, op="kernel.fanin", params=getattr(n, "params", {}) or {})
            continue

    # 2) flow.parallel -> explicit chain, keeping node_id as entry (stable)
    for nid, n in list(getattr(graph, "nodes", {}).items()):
        op = str(getattr(n, "op", "") or "")
        if op != "flow.parallel":
            continue

        params = getattr(n, "params", {}) or {}
        branches = params.get("branches", {}) or {}
        if not isinstance(branches, dict) or not branches:
            # Degenerate: replace with noop
            graph.nodes[nid] = IRNode(node_id=nid, op="kernel.noop", params={"kind": "empty-parallel"})
            continue

        mode = str(params.get("mode", "sequential") or "sequential")
        try:
            max_workers = int(params.get("max_workers")) if params.get("max_workers") is not None else None
        except Exception:
            max_workers = None

        def _parse_branch(v) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
            if isinstance(v, list):
                return list(v), {}
            if isinstance(v, dict):
                st = v.get("steps", []) or []
                ex = v.get("export", {}) or {}
                if not isinstance(st, list):
                    raise ValueError("flow.parallel branch.steps must be list")
                if not isinstance(ex, dict):
                    raise ValueError("flow.parallel branch.export must be dict")
                return list(st), {str(k): str(val) for k, val in ex.items()}
            raise ValueError("flow.parallel branch must be list or mapping")

        branch_names = sorted([str(k) for k in branches.keys()])

        # Capture & remove outgoing edges from the legacy node.
        outgoing = [e for e in list(getattr(graph, "edges", [])) if str(getattr(e, "src", "")) == nid]
        graph.edges = [e for e in list(getattr(graph, "edges", [])) if str(getattr(e, "src", "")) != nid]

        # Replace node with kernel.parallel_init (stable node_id)
        graph.nodes[nid] = IRNode(
            node_id=nid,
            op="kernel.parallel_init",
            params={"branches": branch_names, "requested_mode": mode, "max_workers": max_workers},
        )

        prev_exit = nid
        for bname in branch_names:
            steps, export_map = _parse_branch(branches.get(bname))
            enter = IRNode(node_id=cx.nid("k"), op="kernel.parallel_branch_enter", params={"branch": bname})
            graph.add_node(enter)
            graph.add_edge(IREdge(src=prev_exit, dst=enter.node_id))

            b_entry, b_exit = _compile_seq(graph, cx, list(steps))
            graph.add_edge(IREdge(src=enter.node_id, dst=b_entry))

            ex = IRNode(node_id=cx.nid("k"), op="kernel.parallel_branch_exit", params={"branch": bname, "export": export_map})
            graph.add_node(ex)
            graph.add_edge(IREdge(src=b_exit, dst=ex.node_id))
            prev_exit = ex.node_id

        commit = IRNode(node_id=cx.nid("k"), op="kernel.parallel_commit", params={})
        graph.add_node(commit)
        graph.add_edge(IREdge(src=prev_exit, dst=commit.node_id))

        # Reconnect original outgoing edges from commit
        for e in outgoing:
            graph.add_edge(
                IREdge(
                    src=commit.node_id,
                    dst=e.dst,
                    when=getattr(e, "when", None),
                    gate=getattr(e, "gate", None),
                    src_port=getattr(e, "src_port", None),
                    dst_port=getattr(e, "dst_port", None),
                )
            )

    return graph

