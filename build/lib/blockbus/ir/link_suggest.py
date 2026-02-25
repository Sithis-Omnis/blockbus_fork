from __future__ import annotations

"""Suggest and apply compatible links between existing IR nodes.

This module is deliberately minimal and deterministic:
- Compatibility is checked via OpSpec in_ports/out_ports schemas.
- For tools.call, output ports can be enriched from ToolSpec.outputs.
- Optional transducer chains (depth<=2) can be proposed when no direct schema overlap exists.

It is used by the CLI (graph doctor) and can be reused by other tooling.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .graph import CognitiveGraph, IREdge, IRNode


@dataclass
class LinkSuggestion:
    src: str
    dst: str
    src_port: str
    dst_port: str
    chain: List[str]
    score: int
    overlap: List[str]
    reason: str = ""
    # Store schema target for autowiring in apply
    target_schema: Optional[str] = None


CORE_VIEWS: Set[str] = {"data.text/v1", "data.json/v1"}


def _schema_overlap(a: Sequence[str], b: Sequence[str]) -> List[str]:
    A = {str(x) for x in (a or []) if x}
    return [str(x) for x in (b or []) if x and str(x) in A]


def _is_view_schema(s: str) -> bool:
    return str(s) in CORE_VIEWS


def _has_view_overlap(a: Sequence[str], b: Sequence[str]) -> bool:
    return any(_is_view_schema(x) for x in _schema_overlap(a, b))


def _tool_name_from_params(project, params: Dict[str, Any]) -> str:
    prof = params.get("profile") or params.get("tool_profile")
    if isinstance(prof, str) and hasattr(project, "tool_profiles") and prof in getattr(project, "tool_profiles", {}):
        try:
            return str(project.tool_profiles[prof].tool)
        except Exception:
            return ""
    name = params.get("name") or params.get("tool")
    return str(name) if isinstance(name, str) else ""


def _schemas_for_tool_output(project, tool_name: str, port: str) -> List[str]:
    spec = None
    try:
        spec = project.tools.get_spec(tool_name) if hasattr(project, "tools") else None
    except Exception:
        spec = None
    outs = spec.get("outputs") if isinstance(spec, dict) else None
    if not isinstance(outs, list):
        return []

    def find_output(nm: str) -> Optional[Dict[str, Any]]:
        for o in outs:
            if not isinstance(o, dict):
                continue
            on = str(o.get("name") or "out")
            if on == nm:
                return o
        return None

    if port == "out":
        o = find_output("out") or (outs[0] if outs else None)
        if isinstance(o, dict):
            return [str(x) for x in (o.get("schemas") or []) if x]
        return []
    if port.startswith("out."):
        nm = port.split(".", 1)[1]
        o = find_output(nm)
        if isinstance(o, dict):
            return [str(x) for x in (o.get("schemas") or []) if x]
    return []


def _schemas_for_out_port(project, node: IRNode, port: str) -> List[str]:
    meta = project.ops.get_meta(node.op) if project.ops.get(node.op) is not None else None
    spec = getattr(meta, "spec", None) if meta is not None else None
    if spec is None:
        if node.op == "input.normalize" and port == "out":
            return ["data.text/v1", "data.json/v1"]
        return []
    out_ports = getattr(spec, "out_ports", {}) or {}

    if node.op == "tools.call":
        tool_name = _tool_name_from_params(project, node.params)
        if port == "out.result":
             return ["tool.result/v1"]
        if tool_name:
             return _schemas_for_tool_output(project, tool_name, port)

    p = out_ports.get(port)
    if p:
        return [str(x) for x in (getattr(p, "schemas", []) or []) if x]
    return []


def _schemas_for_in_port(project, node: IRNode, port: str) -> List[str]:
    meta = project.ops.get_meta(node.op) if project.ops.get(node.op) is not None else None
    spec = getattr(meta, "spec", None) if meta is not None else None
    if spec is None:
        if node.op == "llm.chat" and port == "in":
            return ["data.text/v1"]
        return []
    in_ports = getattr(spec, "in_ports", {}) or {}
    p = in_ports.get(port)
    if p:
        return [str(x) for x in (getattr(p, "schemas", []) or []) if x]
    return []


def _transducers(project) -> List[Tuple[str, List[str], List[str]]]:
    out = []
    for name, meta in project.ops.list().items():
        if not name.startswith("transduce."):
            continue
        spec = meta.spec
        if not spec:
            continue
        in_p = spec.in_ports.get("in")
        out_p = spec.out_ports.get("out")
        if in_p and out_p:
            out.append((name, list(in_p.schemas), list(out_p.schemas)))
    return out


def suggest_links(
    project,
    graph: CognitiveGraph,
    *,
    max_chain: int = 2,
    direct_only: bool = False,
    limit: int = 200,
) -> List[LinkSuggestion]:
    existing = {(e.src, e.dst) for e in graph.edges}
    trans = _transducers(project) if (max_chain and not direct_only) else []

    nodes = list(graph.nodes.values())
    out: List[LinkSuggestion] = []

    for s in nodes:
        for t in nodes:
            if s.node_id == t.node_id: continue
            if (s.node_id, t.node_id) in existing: continue

            meta_s = project.ops.get_meta(s.op) if project.ops.get(s.op) is not None else None
            meta_t = project.ops.get_meta(t.op) if project.ops.get(t.op) is not None else None
            spec_s = getattr(meta_s, "spec", None) if meta_s else None
            spec_t = getattr(meta_t, "spec", None) if meta_t else None

            out_ports = list(getattr(spec_s, "out_ports", {}).keys()) if spec_s else ["out"]
            in_ports = list(getattr(spec_t, "in_ports", {}).keys()) if spec_t else ["in"]
            if not out_ports: out_ports = ["out"]
            if not in_ports: in_ports = ["in"]

            if s.op == "tools.call":
                tool_name = _tool_name_from_params(project, s.params)
                ts = project.tools.get_spec(tool_name) if tool_name and hasattr(project.tools, "get_spec") else None
                outs = ts.get("outputs") if isinstance(ts, dict) else None
                if isinstance(outs, list):
                    for o in outs:
                        if isinstance(o, dict):
                            nm = str(o.get("name") or "out")
                            if nm and nm != "out":
                                out_ports.append(f"out.{nm}")
                if "out.result" not in out_ports:
                    out_ports.append("out.result")

            for sp in out_ports:
                s_schemas = _schemas_for_out_port(project, s, sp)
                for dp in in_ports:
                    t_schemas = _schemas_for_in_port(project, t, dp)

                    # Smarter Defaults: Automate $input.text mapping for common nodes
                    if "data.text/v1" in t_schemas:
                        if s.op in ("input.normalize", "input.user_text") and sp == "out":
                             out.append(LinkSuggestion(s.node_id, t.node_id, sp, dp, ["transduce.extract"], 95, ["data.text/v1"], reason="Auto-wire $input.text via transduce.extract", target_schema="data.text/v1"))
                             continue

                    ov = _schema_overlap(s_schemas, t_schemas)
                    if ov:
                        score = 100
                        if sp == "out": score += 5
                        if dp == "in": score += 5
                        if any(_is_view_schema(x) for x in ov): score += 3
                        reason = f"Direct overlap: {ov[0]}"
                        out.append(LinkSuggestion(s.node_id, t.node_id, sp, dp, [], score, ov[:8], reason=reason))
                        continue

                    if direct_only or max_chain <= 0: continue

                    chains = _enumerate_chains(s_schemas, t_schemas, trans, min(2, max_chain))
                    if not chains: continue

                    best = None
                    for ch, final_ov in chains:
                        sc, tag = _score_chain(ch, final_ov)
                        if sp == "out": sc += 1
                        if dp == "in": sc += 1
                        key = (sc, -len(ch), "::".join(ch))
                        if best is None or key > (best[2], -len(best[0]), "::".join(best[0])):
                            best = (ch, final_ov, sc, tag)

                    if best:
                        chain, final_ov, score, reason = best
                        target = final_ov[0] if final_ov else None
                        out.append(LinkSuggestion(s.node_id, t.node_id, sp, dp, chain, score, final_ov[:8], reason=reason, target_schema=target))

    out.sort(key=lambda x: x.score, reverse=True)
    return out[:limit]


def apply_link_suggestions(
    project,
    graph: CognitiveGraph,
    suggestions: List[LinkSuggestion],
    *,
    expert: bool = False,
    max_add: int = 10,
    add_gates: bool = True,
    gate_mode: str = "block",
) -> Dict[str, Any]:
    applied = 0
    added_nodes = 0
    added_edges = 0
    created_nodes = []
    created_edges = []

    for s in suggestions[:max_add]:
        if not s.chain:
            gate = None
            if add_gates:
                 gate = {"type": "port_contract", "mode": gate_mode}
            e = IREdge(src=s.src, dst=s.dst, src_port=s.src_port, dst_port=s.dst_port, gate=gate)
            graph.add_edge(e)
            added_edges += 1
            created_edges.append(e)
            applied += 1
        else:
            prev = s.src
            prev_port = s.src_port
            for i, op_name in enumerate(s.chain):
                nid = f"auto_{s.src}_{s.dst}_{i}"
                params = {}
                if i == 0 and prev_port != "out":
                    params["input"] = prev_port
                if op_name == "transduce.extract" and s.target_schema:
                    params["as"] = s.target_schema

                n = IRNode(nid, op_name, params=params)
                graph.add_node(n)
                added_nodes += 1
                created_nodes.append({"id": nid, "op": op_name})
                e = IREdge(src=prev, dst=nid, src_port=prev_port, dst_port="in")
                graph.add_edge(e)
                added_edges += 1
                created_edges.append(e)
                prev = nid
                prev_port = "out"
            e = IREdge(src=prev, dst=s.dst, src_port=prev_port, dst_port=s.dst_port)
            graph.add_edge(e)
            added_edges += 1
            created_edges.append(e)
            applied += 1

    return {
        "applied": applied,
        "added_nodes": added_nodes,
        "added_edges": added_edges,
        "created_nodes": created_nodes,
        "created_edges": created_edges
    }


def _enumerate_chains(start: List[str], goal: List[str], trans: List[Tuple[str, List[str], List[str]]], max_depth: int) -> List[Tuple[List[str], List[str]]]:
    found = []
    for name, tin, tout in trans:
        if _schema_overlap(start, tin):
            ov = _schema_overlap(tout, goal)
            if ov: found.append(([name], ov))

    if max_depth >= 2:
        for n1, tin1, tout1 in trans:
            if _schema_overlap(start, tin1):
                for n2, tin2, tout2 in trans:
                    if _schema_overlap(tout1, tin2):
                        ov = _schema_overlap(tout2, goal)
                        if ov: found.append(([n1, n2], ov))
    return found


def _score_chain(chain: List[str], overlap: List[str]) -> Tuple[int, str]:
    base = 80 if len(chain) == 1 else 60
    if any(_is_view_schema(x) for x in overlap): base += 2

    reason = "Via transducers"
    if "transduce.extract" in chain:
        reason = "Prefer transduce.extract"
    if overlap:
        reason += f" ({overlap[0]})"
    if "transduce.parse_json" in chain:
        base -= 10
        reason += " (lossy: parse_json)"
    return base, reason
