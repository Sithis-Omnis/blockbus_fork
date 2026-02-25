from __future__ import annotations

"""Runtime kernel for executing a CognitiveGraph.

Key concepts
------------
- **when**: activation condition ("quand")
- **gate**: contract/policy ("contrat")

The kernel is intentionally small and generic.
It knows nothing about LLMs/tools/agents: it only schedules nodes and checks
edge controls.

State naming
------------
Internally we call the mutable mapping a **RunState**. Historically the code
used "env"; we still accept it as an alias for compatibility.
"""

import inspect
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .state import RunContext, RunState
from ..ir.graph import CognitiveGraph, IREdge, IRNode
from ..gates import eval_gate, GateResult


class KernelError(RuntimeError):
    pass


@dataclass
class KernelStats:
    steps: int = 0
    visited: List[str] = field(default_factory=list)

@dataclass
class KernelFrontier:
    queue: List[str]
    steps: int
    stats: KernelStats
    finished: bool = False


NodeExecutor = Callable[[IRNode, Dict[str, Any], Any], Any]


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class RuntimeKernel:
    def __init__(
        self,
        *,
        eval_when: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
        eval_edge: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        stuck_is_error: bool = False,
        edge_strategy: str = "first",
        emit_legacy_edge_fire: bool = False,
    ):
        # If eval_when is not provided, fall back to eval_edge.
        self._eval_when = eval_when
        self._eval_edge = eval_edge
        self._event_sink = event_sink
        self._stuck_is_error = stuck_is_error
        self._edge_strategy = str(edge_strategy or "first").lower()
        self._emit_legacy_edge_fire = bool(emit_legacy_edge_fire)

    # ----------------------------- public API -----------------------------

    def run(
        self,
        graph: CognitiveGraph,
        *,
        state: Optional[Dict[str, Any]] = None,
        env: Optional[Dict[str, Any]] = None,  # legacy alias
        ctx: Any = None,
        execute_node: NodeExecutor,
        start: Optional[str] = None,
        max_steps: int = 100_000,
    ) -> KernelStats:
        """Execute a graph synchronously."""
        st = self._coerce_state(state=state, env=env)
        cctx = ctx

        # Expose event sink to operators via state._bb.event_sink
        if self._event_sink is not None:
            st.bb["event_sink"] = self._event_sink

        if not isinstance(graph, CognitiveGraph):
            raise KernelError("graph must be a CognitiveGraph")
        if not graph.nodes:
            return KernelStats(steps=0)

        current = start or getattr(graph, "entry", None)
        if current is None:
            raise KernelError("graph has no entry")
        if current not in graph.nodes:
            raise KernelError(f"entry node not found: {current}")

        stats = KernelStats()
        steps = 0

        # Scheduling strategy
        # - "first" (default): take the first outgoing edge that passes
        # - "all": evaluate all outgoing edges; enqueue all that pass
        if self._edge_strategy == "all":
            from collections import deque

            q = deque([current])
            while q:
                current = q.popleft()
                if current is None:
                    continue

                if steps >= max_steps:
                    raise KernelError(f"max_steps exceeded ({max_steps})")

                node = graph.nodes.get(current)
                if node is None:
                    raise KernelError(f"node not found: {current}")

                stats.visited.append(current)
                st.bb["current_node_id"] = current
                st.bb["step"] = steps
                self._emit(st, cctx, {
                    "type": "kernel.node.start",
                    "ts": _utc_iso(),
                    "node_id": current,
                    "op": getattr(node, "op", None),
                })

                res = execute_node(node, st.as_dict() if isinstance(st, RunState) else st, cctx)
                steps += 1

                self._remember_last(st, node_id=current, op=getattr(node, "op", None), result=res)

                self._emit(st, cctx, {
                    "type": "kernel.node.end",
                    "ts": _utc_iso(),
                    "node_id": current,
                    "op": getattr(node, "op", None),
                })

                nxts = self._pick_next_many(graph, current, st, cctx)
                for dst in nxts:
                    q.append(dst)

            stats.steps = steps
            return stats

        while current is not None:
            if steps >= max_steps:
                raise KernelError(f"max_steps exceeded ({max_steps})")

            node = graph.nodes.get(current)
            if node is None:
                raise KernelError(f"node not found: {current}")

            stats.visited.append(current)
            st.bb["current_node_id"] = current
            st.bb["step"] = steps
            self._emit(st, cctx, {
                "type": "kernel.node.start",
                "ts": _utc_iso(),
                "node_id": current,
                "op": getattr(node, "op", None),
            })

            res = execute_node(node, st.as_dict() if isinstance(st, RunState) else st, cctx)
            steps += 1

            self._remember_last(st, node_id=current, op=getattr(node, "op", None), result=res)

            self._emit(st, cctx, {
                "type": "kernel.node.end",
                "ts": _utc_iso(),
                "node_id": current,
                "op": getattr(node, "op", None),
            })

            current = self._pick_next(graph, current, st, cctx)

        stats.steps = steps
        return stats

    async def run_async(
        self,
        graph: CognitiveGraph,
        *,
        state: Optional[Dict[str, Any]] = None,
        env: Optional[Dict[str, Any]] = None,  # legacy alias
        ctx: Any = None,
        execute_node: NodeExecutor,
        start: Optional[str] = None,
        max_steps: int = 100_000,
    ) -> KernelStats:
        """Execute a graph allowing async node executors."""
        st = self._coerce_state(state=state, env=env)
        cctx = ctx

        # Expose event sink to operators via state._bb.event_sink
        if self._event_sink is not None:
            st.bb["event_sink"] = self._event_sink

        if not isinstance(graph, CognitiveGraph):
            raise KernelError("graph must be a CognitiveGraph")
        if not graph.nodes:
            return KernelStats(steps=0)

        current = start or getattr(graph, "entry", None)
        if current is None:
            raise KernelError("graph has no entry")
        if current not in graph.nodes:
            raise KernelError(f"entry node not found: {current}")

        stats = KernelStats()
        steps = 0

        if self._edge_strategy == "all":
            from collections import deque

            q = deque([current])
            while q:
                current = q.popleft()
                if current is None:
                    continue

                if steps >= max_steps:
                    raise KernelError(f"max_steps exceeded ({max_steps})")

                node = graph.nodes.get(current)
                if node is None:
                    raise KernelError(f"node not found: {current}")

                stats.visited.append(current)
                st.bb["current_node_id"] = current
                st.bb["step"] = steps
                self._emit(st, cctx, {
                    "type": "kernel.node.start",
                    "ts": _utc_iso(),
                    "node_id": current,
                    "op": getattr(node, "op", None),
                })

                res = execute_node(node, st.as_dict() if isinstance(st, RunState) else st, cctx)
                if inspect.isawaitable(res):
                    res = await res
                steps += 1

                self._remember_last(st, node_id=current, op=getattr(node, "op", None), result=res)

                self._emit(st, cctx, {
                    "type": "kernel.node.end",
                    "ts": _utc_iso(),
                    "node_id": current,
                    "op": getattr(node, "op", None),
                })

                nxts = self._pick_next_many(graph, current, st, cctx)
                for dst in nxts:
                    q.append(dst)

            stats.steps = steps
            return stats

        while current is not None:
            if steps >= max_steps:
                raise KernelError(f"max_steps exceeded ({max_steps})")

            node = graph.nodes.get(current)
            if node is None:
                raise KernelError(f"node not found: {current}")

            stats.visited.append(current)
            st.bb["current_node_id"] = current
            st.bb["step"] = steps
            self._emit(st, cctx, {
                "type": "kernel.node.start",
                "ts": _utc_iso(),
                "node_id": current,
                "op": getattr(node, "op", None),
            })

            res = execute_node(node, st.as_dict() if isinstance(st, RunState) else st, cctx)
            if inspect.isawaitable(res):
                res = await res
            steps += 1

            self._remember_last(st, node_id=current, op=getattr(node, "op", None), result=res)

            self._emit(st, cctx, {
                "type": "kernel.node.end",
                "ts": _utc_iso(),
                "node_id": current,
                "op": getattr(node, "op", None),
            })

            current = self._pick_next(graph, current, st, cctx)

        stats.steps = steps
        return stats

    def prepare(
        self,
        graph: CognitiveGraph,
        *,
        state: Optional[Dict[str, Any]] = None,
        env: Optional[Dict[str, Any]] = None,
        start: Optional[str] = None,
    ) -> Tuple[RunState, KernelFrontier]:
        st = self._coerce_state(state=state, env=env)
        if self._event_sink is not None:
            st.bb["event_sink"] = self._event_sink

        if not graph.nodes:
            return st, KernelFrontier(queue=[], steps=0, stats=KernelStats(), finished=True)

        current = start or getattr(graph, "entry", None)
        if current is None:
            raise KernelError("graph has no entry")
        if current not in graph.nodes:
            raise KernelError(f"entry node not found: {current}")

        return st, KernelFrontier(queue=[current], steps=0, stats=KernelStats())

    async def step_async(
        self,
        graph: CognitiveGraph,
        frontier: KernelFrontier,
        st: RunState,
        ctx: Any,
        execute_node: NodeExecutor,
    ) -> bool:
        if frontier.finished or not frontier.queue:
            frontier.finished = True
            return False

        current = frontier.queue.pop(0)
        node = graph.nodes.get(current)
        if node is None:
            raise KernelError(f"node not found: {current}")

        frontier.stats.visited.append(current)
        st.bb["current_node_id"] = current
        st.bb["step"] = frontier.steps

        self._emit(st, ctx, {
            "type": "kernel.node.start",
            "ts": _utc_iso(),
            "node_id": current,
            "op": getattr(node, "op", None),
        })

        res = execute_node(node, st.as_dict() if isinstance(st, RunState) else st, ctx)
        if inspect.isawaitable(res):
            res = await res
        frontier.steps += 1

        self._remember_last(st, node_id=current, op=getattr(node, "op", None), result=res)

        self._emit(st, ctx, {
            "type": "kernel.node.end",
            "ts": _utc_iso(),
            "node_id": current,
            "op": getattr(node, "op", None),
        })

        if self._edge_strategy == "all":
            nxts = self._pick_next_many(graph, current, st, ctx)
            for dst in nxts:
                if dst not in frontier.queue:
                    frontier.queue.append(dst)
        else:
            nxt = self._pick_next(graph, current, st, ctx)
            if nxt:
                frontier.queue.append(nxt)

        if not frontier.queue:
            frontier.finished = True

        frontier.stats.steps = frontier.steps
        return True

    def step(
        self,
        graph: CognitiveGraph,
        frontier: KernelFrontier,
        st: RunState,
        ctx: Any,
        execute_node: NodeExecutor,
    ) -> bool:
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        res = self.step_async(graph, frontier, st, ctx, execute_node)
        if inspect.isawaitable(res):
            return loop.run_until_complete(res)
        return res

    # ----------------------------- internals -----------------------------

    def _coerce_state(self, *, state: Optional[Dict[str, Any]], env: Optional[Dict[str, Any]]) -> RunState:
        if state is not None and env is not None:
            raise KernelError("pass only one of state= or env=")
        base = state if state is not None else (env if env is not None else {})
        if isinstance(base, RunState):
            base.ensure()
            return base
        return RunState(base)

    def _remember_last(self, st: RunState, *, node_id: str, op: Optional[str], result: Any) -> None:
        st.bb.setdefault("last", {})
        st.bb["last"] = {
            "node_id": node_id,
            "op": op,
            "result": result,
        }

    def _pick_next(self, graph: CognitiveGraph, node_id: str, st: RunState, ctx: Any) -> Optional[str]:
        nxts = self._pick_next_many(graph, node_id, st, ctx)
        return nxts[0] if nxts else None

    def _pick_next_many(self, graph: CognitiveGraph, node_id: str, st: RunState, ctx: Any) -> List[str]:
        """Evaluate all outgoing edges and return a list of destinations that fired.

        In edge_strategy="first" mode, callers may take only the first.
        In edge_strategy="all" mode, callers enqueue all returned nodes.
        """
        outgoing = [e for e in graph.edges if e.src == node_id]
        if not outgoing:
            return []

        fired: List[str] = []
        fired_edges: List[Dict[str, Any]] = []

        for e in outgoing:
            when_ok = self._when_ok(e, st)
            gate_res = self._gate_eval(graph, e, st, ctx)
            gate_ok = gate_res.allowed

            if when_ok and gate_ok:
                payload = {
                    "ts": _utc_iso(),
                    "src": e.src,
                    "dst": e.dst,
                    "when": getattr(e, "when", None),
                    "gate": getattr(e, "gate", None),
                    "gate_result": {"allowed": True, "reason": gate_res.reason},
                    "src_port": getattr(e, "src_port", None),
                    "dst_port": getattr(e, "dst_port", None),
                }
                # Canonical event name (UI expects this)
                self._emit(st, ctx, {"type": "kernel.edge.fired", **payload})
                # Legacy alias for older logs/specs (optional)
                if self._emit_legacy_edge_fire:
                    self._emit(st, ctx, {"type": "kernel.edge.fire", **payload})

                fired.append(e.dst)
                fired_edges.append({
                    "src": e.src,
                    "dst": e.dst,
                    "when": getattr(e, "when", None),
                    "gate": getattr(e, "gate", None),
                    "src_port": getattr(e, "src_port", None),
                    "dst_port": getattr(e, "dst_port", None),
                })
                # In "first" strategy, stop early.
                if self._edge_strategy != "all":
                    break
                continue

            self._emit(st, ctx, {
                "type": "kernel.edge.blocked",
                "ts": _utc_iso(),
                "src": e.src,
                "dst": e.dst,
                "when": getattr(e, "when", None),
                "gate": getattr(e, "gate", None),
                "src_port": getattr(e, "src_port", None),
                "dst_port": getattr(e, "dst_port", None),
                "blocked_by": {
                    "when": not when_ok,
                    "gate": not gate_ok,
                },
                "gate_result": {"allowed": gate_ok, "reason": gate_res.reason, "details": gate_res.details},
            })

        # Record last edge(s)
        if fired_edges:
            st.bb["last_edge"] = fired_edges[-1]
            st.bb["last_edges"] = fired_edges
        else:
            st.bb["last_edges"] = []

        if not fired and self._stuck_is_error:
            raise KernelError(f"no outgoing edge matched from node: {node_id}")
        return fired

    def _emit(self, st: RunState, ctx: Any, event: Dict[str, Any]) -> None:
        # Standardize core event fields (without introducing heavy event classes).
        if isinstance(ctx, RunContext):
            if ctx.run_id is not None:
                event.setdefault("run_id", ctx.run_id)
        event.setdefault("step", st.bb.get("step"))

        sink = self._event_sink
        if sink is None and isinstance(ctx, RunContext) and ctx.event_sink is not None:
            sink = ctx.event_sink
        if sink is None:
            sink = st.bb.get("event_sink")
        if sink is None:
            return
        try:
            sink(event)
        except Exception:
            return

    def _when_ok(self, edge: IREdge, st: RunState) -> bool:
        expr = getattr(edge, "when", None)
        if not expr:
            return True
        evaluator = self._eval_when or self._eval_edge
        if evaluator is None:
            return False
        try:
            return bool(evaluator(str(expr), st.as_dict()))
        except Exception:
            return False

    def _gate_eval(self, graph: CognitiveGraph, edge: IREdge, st: RunState, ctx: Any) -> GateResult:
        gate = getattr(edge, "gate", None)
        edge_info = None
        try:
            src_op = graph.nodes.get(edge.src).op if edge.src in graph.nodes else None
            dst_op = graph.nodes.get(edge.dst).op if edge.dst in graph.nodes else None
            edge_info = {
                "src_node": edge.src,
                "dst_node": edge.dst,
                "src_op": src_op,
                "dst_op": dst_op,
                "src_port": getattr(edge, "src_port", None) or "out",
                "dst_port": getattr(edge, "dst_port", None) or "in",
            }
        except Exception:
            edge_info = None

        evaluator = self._eval_edge or self._eval_when
        return eval_gate(gate, st.as_dict(), evaluator=evaluator, ctx=ctx, edge_info=edge_info)
