from __future__ import annotations

"""Conservative graph autofix helpers.

These functions are intentionally *boring*:
- They never invent new operators.
- They only fill in missing metadata when it is unambiguous.

Primary use-cases:
- No-code UI exports a graph.json without explicit ports.
- Doctor can fill ports (and optionally add a port_contract gate) when safe.
"""

from dataclasses import replace
from typing import Any, Dict, Optional, Tuple

from .graph import CognitiveGraph, IREdge


def _single_key(d: Any) -> Optional[str]:
    if isinstance(d, dict) and len(d) == 1:
        k = next(iter(d.keys()))
        return str(k)
    return None


def autofix_ports(
    g: CognitiveGraph,
    *,
    get_out_ports: callable,
    get_in_ports: callable,
    add_port_contract_gate: bool = False,
    port_contract_mode: str = "strict",
) -> Dict[str, Any]:
    """Fill missing src_port/dst_port when the op declares exactly one port.

    Parameters
    ----------
    get_out_ports:
        Callable(op_name) -> dict of out ports.
    get_in_ports:
        Callable(op_name) -> dict of in ports.
    add_port_contract_gate:
        If True, add gate `{"type":"port_contract","mode":...}` when edge has no gate.
        This is safe-ish, but still opt-in.
    """

    changed = 0
    filled_ports = 0
    added_gates = 0

    for e in g.edges:
        src = g.nodes.get(e.src)
        dst = g.nodes.get(e.dst)
        if src is None or dst is None:
            continue

        sp = e.src_port
        dp = e.dst_port
        if sp is None:
            sp = _single_key(get_out_ports(getattr(src, "op", "")))
        if dp is None:
            dp = _single_key(get_in_ports(getattr(dst, "op", "")))

        if sp is not None and e.src_port is None:
            e.src_port = sp
            filled_ports += 1
        if dp is not None and e.dst_port is None:
            e.dst_port = dp
            filled_ports += 1

        if add_port_contract_gate and e.gate is None and (e.src_port or e.dst_port):
            e.gate = {"type": "port_contract", "mode": str(port_contract_mode)}
            added_gates += 1

    changed = filled_ports + added_gates
    return {
        "changed": int(changed),
        "filled_ports": int(filled_ports),
        "added_gates": int(added_gates),
    }
