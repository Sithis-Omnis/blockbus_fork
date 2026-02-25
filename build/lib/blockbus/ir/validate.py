from __future__ import annotations

"""IR graph validation (preflight).

This module is intentionally conservative.

BlockBus philosophy:
- the Kernel runs a small, dumb IR graph
- the UI can be assistive, but the runtime must not guess

So this validator focuses on:
- structural integrity (dangling edges, missing entry)
- operator existence (unknown ops)
- basic port compatibility checks (when both sides declare ports)
- gate sanity (unknown gate types will fail-closed at runtime)
- doctrine checks (fan-in without ingress.join)

It returns diagnostics that are stable enough for UI/CLI display.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal

from .graph import CognitiveGraph


Severity = Literal["info", "warn", "error"]


@dataclass
class GraphIssue:
    code: str
    severity: Severity
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    suggest: Dict[str, Any] = field(default_factory=dict)


def _is_structural_op(op: str) -> bool:
    s = str(op or "")
    return s.startswith("kernel.") or s.startswith("flow.")


def _gate_type(gate: Any) -> str:
    """Best-effort gate type identification used for diagnostics."""
    if gate is None or gate is True or gate == "pass":
        return "pass"
    if gate is False:
        return "false"
    if isinstance(gate, str):
        return "expr"
    if isinstance(gate, dict):
        # Dict gates are conventionally `{type: ...}` in gates.py.
        return str(gate.get("type") or "paths")
    return type(gate).__name__


def validate_graph(
    project: Any,
    graph: CognitiveGraph,
    *,
    mode: Literal["warn", "strict"] = "warn",
    include_suggestions: bool = True,
    max_suggestions: int = 50,
) -> List[GraphIssue]:
    """Validate an IR graph and return a list of issues."""

    issues: List[GraphIssue] = []

    # ---- entry sanity ----
    if graph.entry and graph.entry not in graph.nodes:
        issues.append(
            GraphIssue(
                code="E_ENTRY_MISSING",
                severity="error",
                message="graph.entry pointe vers un node_id absent",
                data={"entry": graph.entry},
            )
        )

    # ---- dangling edges ----
    for e in graph.edges:
        if e.src not in graph.nodes or e.dst not in graph.nodes:
            issues.append(
                GraphIssue(
                    code="E_EDGE_DANGLING",
                    severity="error",
                    message="Edge src/dst pointe vers un node_id absent",
                    data={"src": e.src, "dst": e.dst},
                )
            )

    # ---- op existence ----
    ops = getattr(project, "ops", None)
    for nid, n in graph.nodes.items():
        op = str(getattr(n, "op", "") or "")
        if not op:
            issues.append(GraphIssue("E_EMPTY_OP", "error", "Node sans op", {"node_id": nid}))
            continue
        if _is_structural_op(op):
            continue
        try:
            fn = ops.get(op) if ops is not None else None
        except Exception:
            fn = None
        if fn is None:
            issues.append(
                GraphIssue(
                    code="E_UNKNOWN_OP",
                    severity="error",
                    message="Op inconnue (non enregistrée dans project.ops)",
                    data={"node_id": nid, "op": op},
                )
            )

    # ---- ports / compatibility (best-effort) ----
    def _spec_for(op: str):
        try:
            meta = ops.get_meta(op) if ops is not None else None
            return getattr(meta, "spec", None) if meta else None
        except Exception:
            return None

    for e in graph.edges:
        src = graph.nodes.get(e.src)
        dst = graph.nodes.get(e.dst)
        if not src or not dst:
            continue
        sop = str(getattr(src, "op", "") or "")
        dop = str(getattr(dst, "op", "") or "")
        ss = _spec_for(sop)
        ds = _spec_for(dop)
        if ss and ds and e.src_port and e.dst_port:
            outp = getattr(ss, "out_ports", {}).get(e.src_port)
            inp = getattr(ds, "in_ports", {}).get(e.dst_port)
            if outp is not None and inp is not None:
                ok_kind = True
                ok_schema = True
                if outp.kinds and inp.kinds:
                    ok_kind = bool(set(outp.kinds) & set(inp.kinds))
                if outp.schemas and inp.schemas:
                    ok_schema = bool(set(outp.schemas) & set(inp.schemas))
                if not ok_kind:
                    issues.append(
                        GraphIssue(
                            code="E_PORT_KIND_MISMATCH",
                            severity="error",
                            message="Ports incompatibles (kinds disjoints)",
                            data={
                                "src": e.src,
                                "dst": e.dst,
                                "src_op": sop,
                                "dst_op": dop,
                                "src_port": e.src_port,
                                "dst_port": e.dst_port,
                                "src_kinds": list(outp.kinds),
                                "dst_kinds": list(inp.kinds),
                            },
                        )
                    )
                if not ok_schema:
                    issues.append(
                        GraphIssue(
                            code="E_PORT_SCHEMA_MISMATCH",
                            severity="error",
                            message="Ports incompatibles (schemas disjoints)",
                            data={
                                "src": e.src,
                                "dst": e.dst,
                                "src_op": sop,
                                "dst_op": dop,
                                "src_port": e.src_port,
                                "dst_port": e.dst_port,
                                "src_schemas": list(outp.schemas),
                                "dst_schemas": list(inp.schemas),
                            },
                        )
                    )

        # Gate sanity (unknown types will fail-closed at runtime)
        gt = _gate_type(e.gate)
        known = {
            "pass",
            "false",
            "expr",
            "paths",
            "message",
            "message/schema",
            "port_contract",
            "port",
            "ingress.join",
            "ingress/join",
            "ingress_join",
        }
        if gt not in known:
            issues.append(
                GraphIssue(
                    code="W_UNKNOWN_GATE",
                    severity="warn" if mode == "warn" else "error",
                    message="Gate non reconnu (fail-closed à l'exécution)",
                    data={"src": e.src, "dst": e.dst, "gate_type": gt, "gate": e.gate},
                )
            )

    # ---- doctrine: fan-in requires ingress.join (except kernel.join) ----
    inbound: Dict[str, int] = {}
    for e in graph.edges:
        inbound[e.dst] = inbound.get(e.dst, 0) + 1
    for nid, k in inbound.items():
        if k <= 1:
            continue
        n = graph.nodes.get(nid)
        if not n:
            continue
        op = str(getattr(n, "op", "") or "")
        if op == "kernel.join":
            continue
        any_ingress = any(_gate_type(ed.gate) == "ingress.join" for ed in graph.edges if ed.dst == nid)
        if not any_ingress:
            issues.append(
                GraphIssue(
                    code="W_FANIN_WITHOUT_INGRESS_JOIN",
                    severity="warn",
                    message="Nœud avec >1 entrées sans ingress.join (fan-in non conforme à la doctrine)",
                    data={"node_id": nid, "op": op, "inbound": k},
                )
            )

    # ---- suggestions (best-effort, optional) ----
    if include_suggestions:
        try:
            from .link_suggest import suggest_links as _suggest_links

            sugs = _suggest_links(project, graph, max_chain=2, direct_only=False, limit=max_suggestions)
            if sugs:
                issues.append(
                    GraphIssue(
                        code="I_LINK_SUGGESTIONS",
                        severity="info",
                        message="Suggestions de liens/transducers disponibles",
                        data={"count": len(sugs)},
                        suggest={"links": [s.__dict__ for s in sugs[:max_suggestions]]},
                    )
                )
        except Exception:
            pass

    return issues
