from __future__ import annotations

"""Cognitive IR graph (kernel-level).

This IR is intentionally small:
- nodes (operators) are identified by an `op` string
- edges connect node outputs to node inputs
- each edge has two independent controls:
  - `when`: activation condition (timing)
  - `gate`: contract/policy (compatibility/permission)

Ports
-----
Ports are optional but first-class. They are strings like:
- "out" / "in" (defaults)
- "out.text" -> "in.prompt" (examples)

A node can declare multiple input/output ports; the kernel treats port names as
metadata and does not interpret them beyond emitting events.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(init=False)
class IRNode:
    node_id: str
    op: str
    params: Dict[str, Any]

    def __init__(
        self,
        node_id: str,
        op: Optional[str] = None,
        *,
        opcode: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        **_: Any,
    ):
        if op is None:
            op = opcode
        if op is None:
            raise TypeError("IRNode requires 'op' (or legacy 'opcode')")
        self.node_id = str(node_id)
        self.op = str(op)
        self.params = params or {}

    # ---- Backward-compat helpers ----
    @property
    def opcode(self) -> str:  # legacy
        return self.op

    @opcode.setter
    def opcode(self, v: str) -> None:  # legacy
        self.op = str(v)


@dataclass(init=False)
class IREdge:
    src: str
    dst: str
    when: Optional[str]
    gate: Optional[Any]
    src_port: Optional[str]
    dst_port: Optional[str]

    def __init__(
        self,
        src: str,
        dst: str,
        when: Optional[str] = None,
        gate: Optional[Any] = None,
        *,
        condition: Optional[str] = None,  # legacy alias
        src_port: Optional[str] = None,
        dst_port: Optional[str] = None,
        out: Optional[str] = None,   # alias
        into: Optional[str] = None,  # alias
        **_: Any,
    ):
        self.src = str(src)
        self.dst = str(dst)
        self.when = when if when is not None else condition
        self.gate = gate
        self.src_port = src_port if src_port is not None else out
        self.dst_port = dst_port if dst_port is not None else into

    # legacy alias
    @property
    def condition(self) -> Optional[str]:
        return self.when

    @condition.setter
    def condition(self, v: Optional[str]) -> None:
        self.when = v


@dataclass
class CognitiveGraph:
    """A directed graph of IRNode and IREdge."""

    nodes: Dict[str, IRNode] = field(default_factory=dict)
    edges: List[IREdge] = field(default_factory=list)
    entry: Optional[str] = None

    def add_node(self, node: IRNode) -> None:
        self.nodes[node.node_id] = node
        if self.entry is None:
            self.entry = node.node_id

    def add_edge(self, edge: IREdge) -> None:
        self.edges.append(edge)

    def next_edges(self, current_id: str) -> List[IREdge]:
        return [e for e in self.edges if e.src == current_id]
