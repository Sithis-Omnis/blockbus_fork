from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Union

from ..ir.graph import CognitiveGraph, IRNode, IREdge
from .cond import Cond

When = Union[str, Cond, None]
Gate = Union[str, Dict[str, Any], None]


@dataclass
class NodeRef:
    """Lightweight handle returned by Builder.op()."""

    node_id: str

    def __str__(self) -> str:
        return self.node_id


class Builder:
    """Code-first circuit builder (Regime 2).

    The Builder constructs a :class:`~blockbus.ir.graph.CognitiveGraph` (nodes + edges)
    that can be executed by :class:`~blockbus.core.kernel.RuntimeKernel`.

    It does **not** own tools/LLMs/memory — those live in your host app or Project.
    """

    def __init__(self, *, name: str = "graph"):
        self.name = name
        self._nodes: Dict[str, IRNode] = {}
        self._edges: List[IREdge] = []
        self._counter = 0
        self._entry: Optional[str] = None

    def op(self, op: str, /, **params: Any) -> NodeRef:
        """Add a node (operator call).

        Parameters
        ----------
        op:
            Operator name, e.g. "llm.chat" or "tools.call".

        Notes
        -----
        Older docs used the term "opcode". The IR now calls this field `op`.
        """
        nid = self._new_id()
        node = IRNode(node_id=nid, op=str(op), params=params or {})
        self._nodes[nid] = node
        if self._entry is None:
            self._entry = nid
        return NodeRef(nid)

    def node(self, node_id: str, op: str, /, **params: Any) -> NodeRef:
        """Add a node with an explicit id (advanced)."""
        if node_id in self._nodes:
            raise ValueError(f"node_id already exists: {node_id}")
        self._nodes[node_id] = IRNode(node_id=node_id, op=str(op), params=params or {})
        if self._entry is None:
            self._entry = node_id
        return NodeRef(node_id)

    def edge(
        self,
        src: Union[str, NodeRef],
        dst: Union[str, NodeRef],
        *,
        when: When = None,
        gate: Gate = None,
        out: Optional[str] = None,
        into: Optional[str] = None,
        src_port: Optional[str] = None,
        dst_port: Optional[str] = None,
    ) -> None:
        """Add an edge.

        - when: activation condition (timing).
        - gate: edge contract/policy (schema/paths/allow/deny).

        If multiple outgoing edges match, the kernel picks first declared.
        """
        s = src.node_id if isinstance(src, NodeRef) else str(src)
        d = dst.node_id if isinstance(dst, NodeRef) else str(dst)
        cond = None
        if when is not None:
            cond = str(when)
        self._edges.append(
            IREdge(
                src=s,
                dst=d,
                when=cond,
                gate=gate,
                src_port=src_port,
                dst_port=dst_port,
                out=out,
                into=into,
            )
        )

    def entry(self, node: Union[str, NodeRef]) -> None:
        """Set explicit entry node."""
        self._entry = node.node_id if isinstance(node, NodeRef) else str(node)

    def build(self, *, entry: Optional[Union[str, NodeRef]] = None) -> CognitiveGraph:
        g = CognitiveGraph(nodes=dict(self._nodes), edges=list(self._edges))
        if entry is not None:
            self.entry(entry)
        setattr(g, "entry", self._entry)
        setattr(g, "name", self.name)
        return g

    def _new_id(self) -> str:
        self._counter += 1
        return f"n{self._counter:04d}"
