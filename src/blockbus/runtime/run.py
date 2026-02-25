from __future__ import annotations

from typing import Any, Callable, Dict, Optional
from pathlib import Path

from ..core.kernel import RuntimeKernel
from ..core.state import RunState
from ..ir.graph import CognitiveGraph
from ..ir import graph_to_dict, graph_from_dict
from ..utils import deep_copy, dotted_set
from ..circuit.expr import safe_eval
from ..circuit.runtime_execute import exec_ir_node, normalize_input
from ..macroblocks import load_blocks_from_project_root, expand_blocks_in_graph_dict
from ..circuit.compile import lower_flow_nodes_in_graph


def run_graph(
    project,
    graph: CognitiveGraph,
    *,
    input_text: Optional[str] = None,
    state: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, Any]] = None,  # legacy alias
    start: Optional[str] = None,
    max_steps: int = 100_000,
    event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    edge_strategy: str = "first",
    emit_legacy_edge_fire: bool = False,
) -> Dict[str, Any]:
    """Regime 2 helper: execute an IR graph using the same semantics as YAML circuits.

    Returns the final run **state** (mutable mapping). Inspect:
    - state['output']['text']
    - state['vars']
    - state['trace']
    - state['_bb']
    """
    ctx = project
    # Expand UI macro blocks (block.use) to pure ops before execution (best-effort).
    try:
        blocks = load_blocks_from_project_root(getattr(project, 'root', None) or getattr(project, 'project_path', None) or getattr(project, 'path', None) or Path('.'))
        if blocks:
            raw = graph_to_dict(graph)
            raw2 = expand_blocks_in_graph_dict(raw, blocks)
            graph = graph_from_dict(raw2)
    except Exception:
        pass
    # Ensure no composite flow.* nodes reach runtime (Regime-2 safety)
    try:
        graph = lower_flow_nodes_in_graph(graph)
    except Exception:
        pass

    if state is not None and env is not None:
        raise ValueError("pass only one of state= or env=")
    base = state if state is not None else env
    e = deep_copy(base) if base else {}
    rs = RunState(e)
    rs.bb["ctx"] = ctx
    if input_text is not None:
        dotted_set(rs.as_dict(), "input.text", input_text)
        normalize_input(rs.as_dict())

    kernel = RuntimeKernel(
        eval_edge=lambda cond, st: bool(safe_eval(cond, st)),
        event_sink=event_sink,
        edge_strategy=edge_strategy,
        emit_legacy_edge_fire=emit_legacy_edge_fire,
    )
    kernel.run(graph, state=rs, ctx=ctx, execute_node=exec_ir_node, start=start, max_steps=max_steps)
    return rs.as_dict()


async def run_graph_async(
    project,
    graph: CognitiveGraph,
    *,
    input_text: Optional[str] = None,
    state: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, Any]] = None,
    start: Optional[str] = None,
    max_steps: int = 100_000,
    event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    edge_strategy: str = "first",
    emit_legacy_edge_fire: bool = False,
) -> Dict[str, Any]:
    """Async helper: execute an IR graph with async-capable node executors.

    The kernel itself remains deterministic; this only allows ops to be async.
    """
    ctx = project
    if state is not None and env is not None:
        raise ValueError("pass only one of state= or env=")
    base = state if state is not None else env
    e = deep_copy(base) if base else {}
    rs = RunState(e)
    rs.bb["ctx"] = ctx
    if input_text is not None:
        dotted_set(rs.as_dict(), "input.text", input_text)
        normalize_input(rs.as_dict())

    # Ensure no composite flow.* nodes reach runtime (Regime-2 safety)
    try:
        graph = lower_flow_nodes_in_graph(graph)
    except Exception:
        pass

    kernel = RuntimeKernel(
        eval_edge=lambda cond, st: bool(safe_eval(cond, st)),
        event_sink=event_sink,
        edge_strategy=edge_strategy,
        emit_legacy_edge_fire=emit_legacy_edge_fire,
    )
    await kernel.run_async(graph, state=rs, ctx=ctx, execute_node=exec_ir_node, start=start, max_steps=max_steps)
    return rs.as_dict()
