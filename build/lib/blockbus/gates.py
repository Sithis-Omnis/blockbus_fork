from __future__ import annotations

"""Gates v1 (edge contracts).

Design intent
-------------
- `when` answers *when* an edge is eligible.
- `gate` answers *may we / is it compatible?*.

BlockBus gates are deliberately small and fail-closed by default.
They can be overridden explicitly per gate (`on_missing`, `on_error`) but the
core should never "guess".

This module is kernel-friendly: it depends only on small helpers and `Message`.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Sequence, Tuple

from .message import Message
from .repair import RepairEngine
from .utils import dotted_get


Evaluator = Callable[[str, Dict[str, Any]], Any]


@dataclass(frozen=True)
class GateResult:
    allowed: bool
    reason: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


def _allow_on(mode: str) -> bool:
    # mode: "block" (default) or "allow"
    return str(mode or "block").lower() == "allow"


def _extract_last_message(state: Dict[str, Any]) -> Optional[Message]:
    """Return the last Message-like artifact from state.

    Accepts both flat dicts and `{core, ext}` envelopes (via Message.from_wire).
    """
    # Preferred: explicit last message recorded by executors.
    last_m = dotted_get(state, "_bb.last_message", None)
    if isinstance(last_m, Message):
        return last_m
    if isinstance(last_m, dict):
        try:
            return Message.from_wire(last_m)
        except Exception:
            pass

    # Fallback: kernel last result.
    last = dotted_get(state, "_bb.last.result", None)
    if isinstance(last, Message):
        return last
    if isinstance(last, dict):
        try:
            return Message.from_wire(last)
        except Exception:
            return None
    return None


def _select_message_by_port(state: Dict[str, Any], port_name: str) -> Optional[Message]:
    byp = dotted_get(state, "_bb.last_by_port", None)
    if not isinstance(byp, dict):
        return None
    wire = byp.get(str(port_name))
    if isinstance(wire, Message):
        return wire
    if isinstance(wire, dict):
        try:
            return Message.from_wire(wire)
        except Exception:
            return None
    return None


def _extract_messages(state: Dict[str, Any], gate: Dict[str, Any]) -> list[Message]:
    """Return candidate messages for a gate.

    - default: [last_message]
    - if gate.input / gate.inputs provided: select from bundle ports

    Selector forms:
    - "last": primary last_message
    - "port:<name>": select `_bb.last_by_port[<name>]`
    - "<name>": treated as port name if `last_by_port` exists
    """
    sels: list[str] = []
    if isinstance(gate.get("inputs"), list):
        sels = [str(s) for s in gate.get("inputs") if str(s).strip()]
    elif gate.get("input") is not None:
        sels = [str(gate.get("input"))]

    if not sels:
        m = _extract_last_message(state)
        return [m] if m is not None else []

    out: list[Message] = []
    for s in sels:
        key = s.strip()
        if not key or key == "last":
            m = _extract_last_message(state)
        elif key.startswith("port:"):
            m = _select_message_by_port(state, key.split(":", 1)[1])
        else:
            m = _select_message_by_port(state, key) or _extract_last_message(state)
        if m is not None:
            out.append(m)
    return out


def _set_primary(state: Dict[str, Any], m: Message, *, port: Optional[str] = None) -> None:
    """Set the primary message in the current bundle (best-effort, no extra trace)."""
    wire = m.to_wire()
    bb = state.setdefault("_bb", {})
    if isinstance(bb, dict):
        bb["last_message"] = wire
        if port:
            bb["primary_port"] = str(port)


def _match_message(m: Message, *, kinds: Sequence[str] | None, schemas: Sequence[str] | None) -> bool:
    if kinds:
        if m.payload.kind not in set(map(str, kinds)):
            return False
    if schemas:
        if m.payload.kind != "structured" or m.payload.structured is None:
            return False
        if m.payload.structured.schema_uri not in set(map(str, schemas)):
            return False
    return True




def _emit_gate_event(state: Dict[str, Any], etype: str, details: Dict[str, Any]) -> None:
    bb = state.get('_bb') if isinstance(state.get('_bb'), dict) else {}
    sink = bb.get('event_sink') if isinstance(bb, dict) else None
    if callable(sink):
        try:
            from datetime import datetime, timezone
            sink({
                'type': etype,
                'ts': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                **(details or {}),
            })
        except Exception:
            pass


def _repair_llm_allowed(ctx: Any, *, schema: Optional[str] = None) -> bool:
    """Project-level policy gate for LLM-powered repair.

    Fail-closed by default.
    """
    if ctx is None:
        return False
    try:
        if not bool(getattr(ctx, 'repair_allow_llm', False)):
            return False
        allowed = getattr(ctx, 'repair_llm_allowed_schemas', [])
        if schema and isinstance(allowed, list) and allowed:
            return str(schema) in set(map(str, allowed))
        # If no allowlist provided, deny by default (boring + safe).
        return False
    except Exception:
        return False

def _remember_message(state: Dict[str, Any], m: Message) -> None:
    """Best-effort: record a repaired message into state for downstream gates/UI."""
    wire = m.to_wire()
    state.setdefault("trace", []).append(wire)
    bb = state.setdefault("_bb", {})
    if isinstance(bb, dict):
        bb["last_message"] = wire
        lm = bb.get("last_messages")
        if not isinstance(lm, list):
            lm = []
            bb["last_messages"] = lm
        lm.append(wire)
        sink = bb.get("event_sink")
        if callable(sink):
            try:
                from datetime import datetime, timezone
                sink({
                    "type": "gate.repair",
                    "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                    "node_id": bb.get("current_node_id"),
                    "message": wire,
                })
            except Exception:
                pass


def _repair_mode_from_gate(gate: Dict[str, Any]) -> str:
    # gate.repair may be True/False or a dict.
    rm = gate.get("repair_mode")
    if rm:
        return str(rm)
    r = gate.get("repair")
    if isinstance(r, dict) and r.get("mode"):
        return str(r.get("mode"))
    return "deterministic"


def _repair_llm_enabled(gate: Dict[str, Any]) -> bool:
    r = gate.get("repair")
    if isinstance(r, dict):
        return bool(r.get("llm", False)) or str(r.get("mode", "")).lower() == "llm"
    # explicit flag
    return bool(gate.get("repair_llm", False))


def _as_str_list(x: Any) -> Optional[list[str]]:
    if x is None:
        return None
    if isinstance(x, str):
        s = x.strip()
        return [s] if s else None
    if isinstance(x, (list, tuple, set)):
        out = [str(i) for i in x if str(i).strip()]
        return out or None
    # best-effort scalar
    s = str(x).strip()
    return [s] if s else None



def eval_gate(
    gate: Any,
    state: Dict[str, Any],
    *,
    evaluator: Optional[Evaluator] = None,
    ctx: Any = None,
    edge_info: Optional[Dict[str, Any]] = None,
) -> GateResult:
    """Evaluate a gate against the current state.

    Parameters
    ----------
    gate:
        Gate value (None/True/False/str/dict).
    state:
        Mutable run state as a dict.
    evaluator:
        Optional expression evaluator (same signature as kernel eval_edge).
    ctx:
        Optional run context / project (for ops registry lookups).
    edge_info:
        Optional info dict (src_op/dst_op/src_port/dst_port) used by port gates.
    """

    if gate is None or gate is True or gate == "pass":
        return GateResult(True)
    if gate is False:
        return GateResult(False, reason="gate=false")

    # External registry override (legacy hook): state['_bb']['gates'](gate, state)
    reg = dotted_get(state, "_bb.gates", None)
    if callable(reg):
        try:
            ok = bool(reg(gate, state))
            return GateResult(ok, reason="host-registry")
        except Exception as e:
            return GateResult(False, reason="host-registry-error", details={"error": repr(e)})

    # String gate: treat as expression.
    if isinstance(gate, str):
        if evaluator is None:
            return GateResult(False, reason="no-evaluator")
        try:
            return GateResult(bool(evaluator(gate, state)), reason="expr")
        except Exception as e:
            return GateResult(False, reason="expr-error", details={"error": repr(e), "expr": gate})

    # Dict gates.
    if isinstance(gate, dict):
        gtype = gate.get("type")
        on_missing = gate.get("on_missing", "block")
        on_error = gate.get("on_error", "block")

        # --- require paths ---
        if gtype in (None, "paths") and ("require" in gate or gtype == "paths"):
            req = gate.get("require") or []
            if not isinstance(req, list):
                req = [req]
            missing = []
            for path in req:
                if dotted_get(state, str(path), None) is None:
                    missing.append(str(path))
            if missing:
                return GateResult(_allow_on(on_missing), reason="missing-paths", details={"missing": missing})
            return GateResult(True, reason="paths")

        # --- expression ---
        if gtype == "expr" or "expr" in gate:
            expr = gate.get("expr")
            if not expr or evaluator is None:
                return GateResult(_allow_on(on_missing), reason="no-evaluator")
            try:
                return GateResult(bool(evaluator(str(expr), state)), reason="expr")
            except Exception as e:
                return GateResult(_allow_on(on_error), reason="expr-error", details={"error": repr(e), "expr": str(expr)})

        # --- message gate (schema/kind + optional epistemic/privacy filters) ---
        if gtype in ("message/schema", "message") or "schemas" in gate or "schema" in gate or "kinds" in gate:
            cands = _extract_messages(state, gate)
            if not cands:
                return GateResult(_allow_on(on_missing), reason="no-last-message")

            schemas = _as_str_list(gate.get("schemas")) or _as_str_list(gate.get("schema"))
            kinds = _as_str_list(gate.get("kinds"))
            epi = _as_str_list(gate.get("epistemic_modes")) or _as_str_list(gate.get("epistemic_mode"))
            scopes = _as_str_list(gate.get("privacy_scopes")) or _as_str_list(gate.get("privacy_scope"))

            mode = str(gate.get("mode") or "any").lower()  # any|all
            matched: Optional[Message] = None
            oks: list[bool] = []
            for m in cands:
                ok_i = _match_message(m, kinds=kinds, schemas=schemas)
                if ok_i and epi:
                    ok_i = m.epistemic.mode in set(map(str, epi))
                if ok_i and scopes:
                    ok_i = m.privacy.scope in set(map(str, scopes))
                oks.append(bool(ok_i))
                if ok_i and matched is None:
                    matched = m

            ok = all(oks) if mode == "all" else any(oks)

            if ok and matched is not None and str(gate.get("set_primary") or "").lower() == "matched":
                _set_primary(state, matched)

            return GateResult(
                bool(ok),
                reason="message",
                details={
                    "candidates": len(cands),
                    "matched": bool(matched is not None),
                    "epistemic_mode": getattr(getattr(matched or cands[0], "epistemic", None), "mode", None) if cands else None,
                    "privacy_scope": getattr(getattr(matched or cands[0], "privacy", None), "scope", None) if cands else None,
                    "filters": {"kinds": kinds, "schemas": schemas, "epistemic_modes": epi, "privacy_scopes": scopes},
                },
            )

        # --- port contract gate ---
        if gtype in ("port_contract", "port"):
            cands = _extract_messages(state, gate)
            if not cands:
                return GateResult(_allow_on(on_missing), reason="no-last-message")

            mode = str(gate.get("mode") or "block").lower()  # block|allow|warn|adapt
            do_warn = mode == "warn"
            do_adapt = mode == "adapt" or bool(gate.get("repair"))

            # Explicit contract in gate (most minimal form)
            dst_accepts = gate.get("dst_accepts") or gate.get("accepts")
            if isinstance(dst_accepts, dict):
                kinds = _as_str_list(dst_accepts.get("kinds"))
                schemas = _as_str_list(dst_accepts.get("schemas"))
                matched = None
                ok = False
                for m in cands:
                    ok = _match_message(m, kinds=kinds, schemas=schemas)
                    if ok:
                        matched = m
                        break
                    if (not ok) and do_adapt and schemas:
                        schema0 = (schemas[0] if isinstance(schemas, list) and schemas else None)
                        enable_llm_req = _repair_llm_enabled(gate)
                        enable_llm = bool(enable_llm_req and _repair_llm_allowed(ctx, schema=schema0))
                        if enable_llm_req and not enable_llm:
                            _emit_gate_event(state, "policy.denied.repair_llm", {"schema": schema0})
                        engine = RepairEngine(enable_llm=enable_llm)
                        rr = engine.repair(
                            m,
                            expected_kinds=kinds,
                            expected_schemas=schemas,
                            mode=_repair_mode_from_gate(gate),
                            ctx=ctx,
                            state=state,
                            llm_profile=getattr(ctx, "repair_llm_profile", None) if ctx is not None else None,
                        )
                        if rr.ok and rr.message is not None:
                            _remember_message(state, rr.message)
                            ok = _match_message(rr.message, kinds=kinds, schemas=schemas)
                            if ok:
                                matched = rr.message
                                return GateResult(True, reason="port_contract(explicit,adapt)", details={"repair_reason": rr.reason})
                if ok and matched is not None and str(gate.get("set_primary") or "").lower() == "matched":
                    _set_primary(state, matched)
                if (not ok) and do_warn:
                    _emit_gate_event(state, "gate.warn.port_contract", {"expected": {"kinds": kinds, "schemas": schemas}, "candidates": len(cands)})
                    return GateResult(True, reason="port_contract(explicit,warn)", details={"expected": {"kinds": kinds, "schemas": schemas}, "candidates": len(cands)})
                return GateResult(bool(ok), reason="port_contract(explicit)")

            # Opspec-derived contract (requires ctx + edge_info)
            if ctx is None or edge_info is None:
                return GateResult(False, reason="port_contract(no-ctx)")

            try:
                ops = getattr(ctx, "ops", None)
                if ops is None or not hasattr(ops, "get_meta"):
                    return GateResult(False, reason="port_contract(no-ops)")

                dst_op = edge_info.get("dst_op")
                dst_port = edge_info.get("dst_port") or "in"
                meta = ops.get_meta(str(dst_op)) if dst_op else None
                spec = getattr(meta, "spec", None) if meta else None
                in_ports = getattr(spec, "in_ports", None) if spec else None

                if not isinstance(in_ports, dict) or dst_port not in in_ports:
                    return GateResult(_allow_on(on_missing), reason="port_contract(missing-port)", details={"dst_op": dst_op, "dst_port": dst_port})

                p = in_ports[dst_port]
                kinds = getattr(p, "kinds", [])
                schemas = getattr(p, "schemas", [])
                matched = None
                ok = False
                for m in cands:
                    ok = _match_message(m, kinds=kinds or None, schemas=schemas or None)
                    if ok:
                        matched = m
                        break
                    if (not ok) and do_adapt and schemas:
                        schema0 = (schemas[0] if isinstance(schemas, list) and schemas else None)
                        enable_llm_req = _repair_llm_enabled(gate)
                        enable_llm = bool(enable_llm_req and _repair_llm_allowed(ctx, schema=schema0))
                        if enable_llm_req and not enable_llm:
                            _emit_gate_event(state, "policy.denied.repair_llm", {"schema": schema0})
                        engine = RepairEngine(enable_llm=enable_llm)
                        rr = engine.repair(
                            m,
                            expected_kinds=kinds or None,
                            expected_schemas=schemas or None,
                            mode=_repair_mode_from_gate(gate),
                            ctx=ctx,
                            state=state,
                            llm_profile=getattr(ctx, "repair_llm_profile", None) if ctx is not None else None,
                        )
                        if rr.ok and rr.message is not None:
                            _remember_message(state, rr.message)
                            ok = _match_message(rr.message, kinds=kinds or None, schemas=schemas or None)
                            if ok:
                                matched = rr.message
                                return GateResult(True, reason="port_contract(opspec,adapt)", details={"dst_op": dst_op, "dst_port": dst_port, "repair_reason": rr.reason})
                if ok and matched is not None and str(gate.get("set_primary") or "").lower() == "matched":
                    _set_primary(state, matched)
                if (not ok) and do_warn:
                    _emit_gate_event(state, "gate.warn.port_contract", {"dst_op": dst_op, "dst_port": dst_port, "expected": {"kinds": list(kinds or []), "schemas": list(schemas or [])}, "candidates": len(cands)})
                    return GateResult(True, reason="port_contract(opspec,warn)", details={"dst_op": dst_op, "dst_port": dst_port, "expected": {"kinds": list(kinds or []), "schemas": list(schemas or [])}, "candidates": len(cands)})
                return GateResult(bool(ok), reason="port_contract(opspec)", details={"dst_op": dst_op, "dst_port": dst_port, "candidates": len(cands)})

            except Exception as e:
                return GateResult(_allow_on(on_error), reason="port_contract(error)", details={"error": repr(e)})


        # --- ingress join gate (fan-in coordination) ---
        # This gate stores the current message into an ingress buffer for the
        # destination node, and blocks until all required slots are present.
        #
        # Typical use: attach `ingress.join` to multiple edges targeting the same
        # merge node. The last arriving edge "unblocks" the merge.
        #
        # Parameters (dict)
        # - group: ingress group key (default: dst_node)
        # - slot: slot name (default: src_node)
        # - require: list of required slot names; if empty => always allow
        # - input/inputs: message selectors (same as message/schema), default: last
        if gtype in ("ingress.join", "ingress/join", "ingress_join"):
            cands = _extract_messages(state, gate)
            if not cands:
                return GateResult(_allow_on(on_missing), reason="ingress.join(no-message)")
            m = cands[0]

            # Derive group/slot defaults from edge_info when available.
            group = gate.get("group") or gate.get("key")
            if not group:
                group = edge_info.get("dst_node") if isinstance(edge_info, dict) else "default"
            slot = gate.get("slot") or gate.get("name")
            if not slot:
                slot = edge_info.get("src_node") if isinstance(edge_info, dict) else "slot"

            req = gate.get("require") or gate.get("requires") or gate.get("required") or []
            if req is None:
                req = []
            if not isinstance(req, list):
                req = [req]
            req = [str(x) for x in req if str(x).strip()]

            bb = state.setdefault("_bb", {})
            if not isinstance(bb, dict):
                bb = {}
                state["_bb"] = bb

            ing = bb.setdefault("ingress", {})
            if not isinstance(ing, dict):
                ing = {}
                bb["ingress"] = ing

            gkey = str(group)
            grp = ing.setdefault(gkey, {})
            if not isinstance(grp, dict):
                grp = {}
                ing[gkey] = grp

            slots = grp.setdefault("slots", {})
            if not isinstance(slots, dict):
                slots = {}
                grp["slots"] = slots

            skey = str(slot)
            slots[skey] = m.to_wire()

            # Persist require list for the group (if provided).
            if req:
                grp["require"] = req

            # Record sources (best-effort).
            srcs = grp.setdefault("sources", {})
            if isinstance(srcs, dict) and isinstance(edge_info, dict):
                srcs[skey] = {
                    "src_node": edge_info.get("src_node"),
                    "src_port": edge_info.get("src_port"),
                    "dst_node": edge_info.get("dst_node"),
                    "dst_port": edge_info.get("dst_port"),
                }

            grp.setdefault("epoch_step", bb.get("step"))

            # Determine readiness.
            req2 = grp.get("require") if isinstance(grp.get("require"), list) else req
            req2 = [str(x) for x in (req2 or []) if str(x).strip()]
            ready = all(r in slots for r in req2) if req2 else True
            grp["ready"] = bool(ready)

            # Emit a lightweight event for UIs/logs.
            sink = bb.get("event_sink")
            if callable(sink):
                try:
                    from datetime import datetime, timezone
                    sink({
                        "type": "kernel.ingress.slot",
                        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                        "group": gkey,
                        "slot": skey,
                        "ready": bool(ready),
                        "have": sorted(list(slots.keys())),
                        "require": req2,
                        "src_node": edge_info.get("src_node") if isinstance(edge_info, dict) else None,
                        "dst_node": edge_info.get("dst_node") if isinstance(edge_info, dict) else None,
                    })
                except Exception:
                    pass

            if not ready:
                return GateResult(False, reason="ingress.join(wait)", details={"group": gkey, "slot": skey, "have": sorted(list(slots.keys())), "require": req2})

            return GateResult(True, reason="ingress.join(ready)", details={"group": gkey, "slot": skey, "have": sorted(list(slots.keys())), "require": req2})


        # Unknown dict gate -> fail closed.
        return GateResult(False, reason="unknown-gate", details={"gate": gate})

    # Unknown type -> fail closed.
    return GateResult(False, reason="unknown-gate-type", details={"type": str(type(gate))})
