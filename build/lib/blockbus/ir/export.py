from __future__ import annotations

"""IR graph JSON export/import.

Why this exists
---------------
For a no-code UI (ReactFlow/Cytoscape/etc.) you need a stable JSON shape.
Dataclasses are fine in Python, but they are not a wire format.

This module defines a *boring* JSON representation:

    {
      "version": 1,
      "entry": "n0",
      "nodes": [{"id": "n0", "op": "llm.prompt", "params": {...}}, ...],
      "edges": [{"src": "n0", "dst": "n1", "when": "...", "gate": {...}, "src_port": "out", "dst_port": "in"}, ...]
    }

Notes
-----
- `gate` is preserved as-is (dict/str/None).
- Ports are optional.
- UI-specific layout (x/y) is intentionally not included here; store it in a
  separate UI layer or embed it in node.params under a reserved namespace.
"""

from typing import Any, Dict

from .graph import CognitiveGraph, IRNode, IREdge


def graph_to_dict(g: CognitiveGraph) -> Dict[str, Any]:
    nodes = []
    for nid, n in g.nodes.items():
        nodes.append({
            "id": str(nid),
            "op": str(n.op),
            "params": n.params or {},
        })

    edges = []
    for e in g.edges:
        edges.append({
            "src": str(e.src),
            "dst": str(e.dst),
            "when": e.when,
            "gate": e.gate,
            "src_port": e.src_port,
            "dst_port": e.dst_port,
        })

    return {
        "version": 1,
        "entry": g.entry,
        "nodes": nodes,
        "edges": edges,
    }


def graph_from_dict(obj: Dict[str, Any]) -> CognitiveGraph:
    if not isinstance(obj, dict):
        raise TypeError("graph_from_dict expects a dict")
    g = CognitiveGraph()
    g.entry = obj.get("entry")
    for n in obj.get("nodes") or []:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id") or n.get("node_id") or "")
        if not nid:
            continue
        g.add_node(IRNode(node_id=nid, op=n.get("op"), params=n.get("params") or {}))
    for e in obj.get("edges") or []:
        if not isinstance(e, dict):
            continue
        src = e.get("src")
        dst = e.get("dst")
        if not src or not dst:
            continue
        g.add_edge(IREdge(
            src=str(src),
            dst=str(dst),
            when=e.get("when"),
            gate=e.get("gate"),
            src_port=e.get("src_port"),
            dst_port=e.get("dst_port"),
        ))
    return g
