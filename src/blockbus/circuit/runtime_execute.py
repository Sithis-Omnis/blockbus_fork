from __future__ import annotations
"""Shared execution semantics for BlockBus circuits.

This module is the bridge between:
- Regime 1: YAML -> compile to IR -> execute
- Regime 2: Python code builds IR directly -> execute

It implements:
- exec_step(...) for a single op
- exec_ir_node(...) for an IR node (opcode + params)
- built-in operations (memory, llm, tools, prompts, guards)
- tiny structural ops emitted by lowering (kernel.*)

The goal is to keep execution semantics consistent across frontends.
"""

from typing import Any, Dict, List, Optional, Tuple, Callable
from pathlib import Path
from datetime import datetime, timezone
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .template import resolve_value, render_template
from .expr import safe_eval
from ..utils import dotted_set, dotted_get, ensure_list, deep_copy
from ..message import Message

# Cap large texts stored in trace messages to keep artifacts reasonable.
MAX_TRACE_TEXT = 20000

# Cap parsing and serialization sizes for JSON views to avoid accidental blowups.
MAX_JSON_TEXT_PARSE = 200000
MAX_OUTPUT_JSON_SERIALIZED = 400000


def _trace_message(
    env: Dict[str, Any],
    m: Message,
    *,
    node_id: Optional[str] = None,
    channel: Optional[str] = None,
    make_primary: bool = True,
) -> Dict[str, Any]:
    """Append a Message to trace + update MessageBundle + emit kernel.message event.

    - env['trace'] keeps a durable list of wire dicts
    - env['_bb']['last_message'] is updated for gates (primary)
    - env['_bb']['last_messages'] keeps a best-effort bundle
    - env['_bb']['last_by_port'] maps channels (e.g. out, out.result) to wires
    - env['_bb']['event_sink'] (if callable) receives a `kernel.message` event

    Returns the wire dict.
    """
    wire = m.to_wire()
    env.setdefault("trace", []).append(wire)

    bb = env.setdefault("_bb", {})
    if isinstance(bb, dict):
        # Bundle fields (best-effort; legacy paths still use last_message).
        if "last_messages" not in bb or not isinstance(bb.get("last_messages"), list):
            bb["last_messages"] = []
        bb["last_messages"].append(wire)
        if channel:
            byp = bb.get("last_by_port")
            if not isinstance(byp, dict):
                byp = {}
                bb["last_by_port"] = byp
            byp[str(channel)] = wire
        if make_primary:
            bb["last_message"] = wire
            if channel:
                bb["primary_port"] = str(channel)
        if node_id is None:
            node_id = bb.get("current_node_id")
        sink = bb.get("event_sink")
        if callable(sink):
            try:
                sink({
                    "type": "kernel.message",
                    "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                    "node_id": node_id,
                    "message": wire,
                })
            except Exception:
                pass
    return wire

def normalize_input(env: Dict[str, Any]):
    text = dotted_get(env, "input.text", "")
    if text is None:
        text = ""
    env.setdefault("input", {})
    env["input"]["text"] = str(text)
    # attempt json
    j = None
    ok = False
    try:
        j = json.loads(env["input"]["text"])
        ok = True
    except Exception:
        pass
    env["input"]["json"] = j if ok else None
    if ok:
        env["input"]["type"] = "json"
        env["input"]["value"] = j
    else:
        # bool/int/float detection (simple)
        t = env["input"]["text"].strip()
        if t.lower() in ("true","false"):
            env["input"]["type"] = "bool"
            env["input"]["value"] = (t.lower()=="true")
        else:
            try:
                env["input"]["type"] = "int"
                env["input"]["value"] = int(t)
            except Exception:
                try:
                    env["input"]["type"] = "float"
                    env["input"]["value"] = float(t)
                except Exception:
                    env["input"]["type"] = "text"
                    env["input"]["value"] = env["input"]["text"]


def exec_ir_node(node, env: Dict[str, Any], ctx):
    """Execute an IRNode using the same semantics as Regime-1 circuits."""
    # runtime_execute uses the YAML step executor. We keep the mapping shape:
    # {"op.name": {params...}}
    return exec_step({node.op: node.params or {}}, env, ctx)

def exec_step(step: Any, env: Dict[str, Any], ctx):
    if not isinstance(step, dict) or len(step) != 1:
        raise ValueError(f"Invalid step: {step}")
    op, params = next(iter(step.items()))
    params = params or {}

    # Backward-compat aliases
    if op in ("input.normalize", "input.text", "input.normalize:"):
        op = "input.normalize"
        params = {}

    # Structural ops emitted by the Regime-1 compiler (control-flow lowering).
    if op.startswith("kernel."):
        return _exec_kernel(op, params, env, ctx)
    if op.startswith("flow."):
        return _exec_flow(op, params, env, ctx)

    # Unified op execution: built-ins + plugins are both registered in ctx.ops.
    fn = getattr(getattr(ctx, "ops", None), "get", lambda _n: None)(op)
    if fn is not None:
        return _op_custom(op, fn, params, env, ctx)

    raise ValueError(f"Unknown op: {op}")


def _exec_kernel(op: str, params: Dict[str, Any], env: Dict[str, Any], ctx):
    """Execute structural nodes produced by compile-time lowering.

    These operations should remain *tiny* and deterministic: bookkeeping,
    counters, and env updates. They must not contain vendor logic.
    """
    if op in ("kernel.noop", "kernel.branch", "kernel.join", "kernel.loop_head"):
        return

    if op == "kernel.loop_setup":
        max_iter = resolve_value(params.get("max_iter", 10), env)
        try:
            max_iter_i = int(max_iter)
        except Exception:
            max_iter_i = 10
        dotted_set(env, "vars.__bb_loop_max", max(0, max_iter_i))
        dotted_set(env, "vars.loop_i", 0)
        return

    if op == "kernel.repeat_setup":
        times = resolve_value(params.get("times", 1), env)
        try:
            n = int(times)
        except Exception:
            n = 0
        dotted_set(env, "vars.__bb_repeat_n", max(0, n))
        dotted_set(env, "vars.loop_i", 0)
        return

    if op == "kernel.loop_inc":
        cur = dotted_get(env, "vars.loop_i", 0)
        try:
            cur_i = int(cur)
        except Exception:
            cur_i = 0
        dotted_set(env, "vars.loop_i", cur_i + 1)
        return

    if op == "kernel.foreach_setup":
        over = params.get("over")
        as_name = str(params.get("as", "item"))
        items = resolve_value(over, env)
        if items is None:
            items = []
        if not isinstance(items, list):
            raise ValueError("kernel.foreach_setup expects list")
        dotted_set(env, "vars.__bb_foreach_items", items)
        dotted_set(env, "vars.__bb_foreach_len", len(items))
        dotted_set(env, "vars.loop_i", 0)
        if items:
            dotted_set(env, f"vars.{as_name}", items[0])
        else:
            dotted_set(env, f"vars.{as_name}", None)
        return

    if op == "kernel.foreach_next":
        as_name = str(params.get("as", "item"))
        cur = dotted_get(env, "vars.loop_i", 0)
        try:
            cur_i = int(cur)
        except Exception:
            cur_i = 0
        nxt = cur_i + 1
        dotted_set(env, "vars.loop_i", nxt)
        items = dotted_get(env, "vars.__bb_foreach_items", [])
        if not isinstance(items, list):
            items = []
        if 0 <= nxt < len(items):
            dotted_set(env, f"vars.{as_name}", items[nxt])
        else:
            dotted_set(env, f"vars.{as_name}", None)
        return



    # --- parallel lowering (deterministic; branches executed sequentially) ---

    if op == "kernel.parallel_init":
        branches = params.get("branches") or []
        if not isinstance(branches, list):
            branches = []
        requested_mode = str(params.get("requested_mode", "sequential") or "sequential").lower()
        try:
            max_workers = int(params.get("max_workers")) if params.get("max_workers") is not None else None
        except Exception:
            max_workers = None

        # Snapshot parent env BEFORE injecting parallel ctx keys.
        parent_snapshot = deep_copy(env)

        # Nested parallel: keep a stack.
        stack = env.get("__bb_parallel_stack")
        if not isinstance(stack, list):
            stack = []
            env["__bb_parallel_stack"] = stack

        ctx_obj = {
            "parent_snapshot": parent_snapshot,
            "results": {},
            "exported_all": {},
            "branches": [str(b) for b in branches],
            "requested_mode": requested_mode,
            "max_workers": max_workers,
        }
        stack.append(ctx_obj)
        env["__bb_parallel_ctx"] = ctx_obj

        if requested_mode not in ("sequential", "seq", "serial", "sync", "false", "0", ""):
            _emit_event(
                env,
                {
                    "type": "kernel.parallel.warning",
                    "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                    "message": "flow.parallel: non-deterministic mode ignored; deterministic sequential execution enforced",
                    "requested_mode": requested_mode,
                    "branches": ctx_obj.get("branches", []),
                    "node_id": (env.get("_bb") or {}).get("current_node_id"),
                },
            )

        _emit_event(
            env,
            {
                "type": "kernel.parallel.init",
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "branches": ctx_obj.get("branches", []),
                "mode": "sequential",
                "node_id": (env.get("_bb") or {}).get("current_node_id"),
            },
        )
        return

    if op == "kernel.parallel_branch_enter":
        ctx_obj = env.get("__bb_parallel_ctx")
        if not isinstance(ctx_obj, dict):
            raise ValueError("kernel.parallel_branch_enter: missing __bb_parallel_ctx")
        bname = str(params.get("branch") or "")
        ctx_obj["current_branch"] = bname

        base = ctx_obj.get("parent_snapshot")
        if not isinstance(base, dict):
            base = dict(env)

        branch_env = deep_copy(base)

        preserved_stack = env.get("__bb_parallel_stack")
        preserved_ctx = env.get("__bb_parallel_ctx")
        env.clear()
        env.update(branch_env)
        env["__bb_parallel_stack"] = preserved_stack
        env["__bb_parallel_ctx"] = preserved_ctx

        _emit_event(
            env,
            {
                "type": "kernel.parallel.branch_enter",
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "branch": bname,
                "node_id": (env.get("_bb") or {}).get("current_node_id"),
            },
        )
        return

    if op == "kernel.parallel_branch_exit":
        ctx_obj = env.get("__bb_parallel_ctx")
        if not isinstance(ctx_obj, dict):
            raise ValueError("kernel.parallel_branch_exit: missing __bb_parallel_ctx")

        bname = str(params.get("branch") or ctx_obj.get("current_branch") or "")
        export_map = params.get("export") or {}
        if not isinstance(export_map, dict):
            export_map = {}

        benv = deep_copy(env)
        # Do not leak internal ctx keys into stored branch env (matches legacy flow.parallel shape).
        for k in ("__bb_parallel_stack", "__bb_parallel_ctx"):
            if k in benv:
                try:
                    del benv[k]
                except Exception:
                    pass

        exported = {}
        for src_path, dst_path in export_map.items():
            try:
                exported[str(dst_path)] = dotted_get(benv, str(src_path), None)
            except Exception:
                exported[str(dst_path)] = None

        results = ctx_obj.get("results")
        if not isinstance(results, dict):
            results = {}
            ctx_obj["results"] = results
        results[bname] = {"env": benv, "exported": exported}

        exported_all = ctx_obj.get("exported_all")
        if not isinstance(exported_all, dict):
            exported_all = {}
            ctx_obj["exported_all"] = exported_all
        exported_all.update(exported)

        # Restore parent snapshot for next branch.
        parent_snapshot = ctx_obj.get("parent_snapshot")
        if not isinstance(parent_snapshot, dict):
            parent_snapshot = {}

        preserved_stack = env.get("__bb_parallel_stack")
        preserved_ctx = env.get("__bb_parallel_ctx")
        env.clear()
        env.update(deep_copy(parent_snapshot))
        env["__bb_parallel_stack"] = preserved_stack
        env["__bb_parallel_ctx"] = preserved_ctx

        _emit_event(
            env,
            {
                "type": "kernel.parallel.branch_exit",
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "branch": bname,
                "exported_keys": list(exported.keys()),
                "node_id": (env.get("_bb") or {}).get("current_node_id"),
            },
        )
        return

    if op == "kernel.parallel_commit":
        ctx_obj = env.get("__bb_parallel_ctx")
        stack = env.get("__bb_parallel_stack")
        if not isinstance(ctx_obj, dict) or not isinstance(stack, list) or not stack:
            raise ValueError("kernel.parallel_commit: missing parallel context")

        results = ctx_obj.get("results") if isinstance(ctx_obj.get("results"), dict) else {}
        exported_all = ctx_obj.get("exported_all") if isinstance(ctx_obj.get("exported_all"), dict) else {}

        dotted_set(env, "vars.parallel", results)
        for dst_path, val in exported_all.items():
            dotted_set(env, str(dst_path), val)

        # Pop current ctx (nested parallel support)
        try:
            stack.pop()
        except Exception:
            pass
        if stack:
            env["__bb_parallel_ctx"] = stack[-1]
        else:
            try:
                env.pop("__bb_parallel_ctx", None)
                env.pop("__bb_parallel_stack", None)
            except Exception:
                pass

        _emit_event(
            env,
            {
                "type": "kernel.parallel.commit",
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "branches": list(results.keys()) if isinstance(results, dict) else [],
                "exported_keys": list(exported_all.keys()) if isinstance(exported_all, dict) else [],
                "node_id": (env.get("_bb") or {}).get("current_node_id"),
            },
        )
        return

    # --- flow.fanin lowering (structural kernel op) ---

    if op == "kernel.fanin":
        src = str(params.get("from", "vars.parallel"))
        par = dotted_get(env, src, {})
        if not isinstance(par, dict):
            raise ValueError("kernel.fanin expects dict at 'from'")
        select = params.get("select", [])
        into = params.get("into")
        collected: Dict[str, Any] = {}

        if select:
            if not isinstance(select, list):
                raise ValueError("kernel.fanin select must be list")
            for it in select:
                if not isinstance(it, dict):
                    continue
                b = str(it.get("branch", ""))
                p = str(it.get("path", ""))
                dst = str(it.get("into", ""))
                if not b or not dst:
                    continue
                benv = (par.get(b) or {}).get("env")
                if isinstance(benv, dict) and p:
                    val = dotted_get(benv, p, None)
                else:
                    val = benv
                dotted_set(env, dst, val)
                collected[f"{b}:{p}"] = val
        else:
            for b, obj in par.items():
                if isinstance(obj, dict) and isinstance(obj.get("exported"), dict):
                    collected[str(b)] = obj["exported"]

        if into:
            dotted_set(env, str(into), collected)
        return


    raise ValueError(f"Unknown kernel op: {op}")


def _resolve_deep(x: Any, env: Dict[str, Any]) -> Any:
    if isinstance(x, dict):
        return {k: _resolve_deep(v, env) for k, v in x.items()}
    if isinstance(x, list):
        return [_resolve_deep(v, env) for v in x]
    return resolve_value(x, env)


def _op_custom(name: str, fn: Callable[..., Any], params: Dict[str, Any], env: Dict[str, Any], ctx: Project) -> Any:
    """Execute a user-defined operator.

    If the operator was registered with inferred/spec'd I/O, we validate inputs/outputs.
    Validation errors are appended to env["trace"] as `error.report/v1`.

    Soft-fail vs strict:
    - If policy.mode == "strict" OR ctx.config.runtime.strict_default is True, input validation errors raise.
    - Otherwise, we log and continue (operator is called with the *raw* dict).
    """

    from pydantic import ValidationError

    meta = None
    try:
        meta = ctx.ops.get_meta(name)
    except Exception:
        meta = None

    # Split params: config (static) + inputs (dynamic via in:)
    op_cfg = {k: v for k, v in (params or {}).items() if k not in ("in", "out")}
    cfg_resolved = _resolve_deep(op_cfg, env)
    pin = _apply_inout(params or {}, env)

    merged: Dict[str, Any] = dict(cfg_resolved)
    merged.update(pin)  # inputs override config on conflicts

    strict_mode = (env.get("policy", {}) or {}).get("mode") == "strict" or bool(getattr(getattr(getattr(ctx, "config", None), "runtime", None), "strict_default", False)) or bool(getattr(ctx, "strict_default", False))

    call_params: Any = merged
    if meta and meta.spec and meta.input_adapter is not None:
        try:
            call_params = meta.input_adapter.validate_python(merged, strict=bool(meta.spec.strict))
        except ValidationError as e:
            _trace_message(
                env,
                Message.structured(
                    "error.report/v1",
                    {
                        "error_code": "OP_INPUT_VALIDATION",
                        "message": f"Input validation failed for op '{name}'",
                        "details": {"errors": e.errors(), "op": name},
                        "retryable": not strict_mode,
                    },
                ),
            )
            if strict_mode:
                raise
            call_params = merged

    produced = fn(call_params, env, ctx)

    # If the operator returns a Message (recommended for UI + gates), trace it
    # and expose it as both `message` and `result`.
    if isinstance(produced, Message):
        node_id = None
        try:
            node_id = (env.get("_bb") or {}).get("current_node_id")
        except Exception:
            node_id = None
        wire = _trace_message(env, produced, node_id=node_id)
        produced = {"message": wire, "result": wire}

    # Optional output validation
    if meta and meta.spec and meta.output_adapter is not None:
        try:
            _ = meta.output_adapter.validate_python(produced, strict=bool(meta.spec.strict))
        except ValidationError as e:
            _trace_message(
                env,
                Message.structured(
                    "error.report/v1",
                    {
                        "error_code": "OP_OUTPUT_VALIDATION",
                        "message": f"Output validation failed for op '{name}'",
                        "details": {"errors": e.errors(), "op": name},
                        "retryable": not strict_mode,
                    },
                ),
            )
            if strict_mode:
                raise

    # Normalize pydantic output objects to dict when needed
    if hasattr(produced, "model_dump") and not isinstance(produced, dict):
        produced = produced.model_dump()

    if not isinstance(produced, dict):
        produced = {"result": produced}

    # Apply side effects
    if isinstance(produced.get("set"), dict):
        _apply_set(produced["set"], env)

    if isinstance(produced.get("emit"), list):
        for step in produced["emit"]:
            exec_step(step, env, ctx)

    # Apply out mapping: map returned keys into env
    out_val = produced.get("result")
    if isinstance(params.get("out"), dict):
        _write_out(params, env, produced)
    return out_val

def _apply_inout(params: Dict[str, Any], env: Dict[str, Any]) -> Dict[str, Any]:
    pin = params.get("in", {})
    if not isinstance(pin, dict):
        pin = {}
    out = {}
    for k, v in pin.items():
        out[k] = resolve_value(v, env)
    return out

def _write_out(params: Dict[str, Any], env: Dict[str, Any], produced: Dict[str, Any]):
    pout = params.get("out", {})
    if not isinstance(pout, dict):
        return
    for k, dest in pout.items():
        if k not in produced:
            continue
        val = produced[k]
        for d in ensure_list(dest):
            dotted_set(env, d, val)


def _apply_set(mapping: Dict[str, Any], env: Dict[str, Any]):
    """Apply produced["set"] onto the environment.

    mapping is {"dotted.path": value}.
    Values are written verbatim (no templating / resolving here).
    """
    if not isinstance(mapping, dict):
        return
    for k, v in mapping.items():
        try:
            dotted_set(env, str(k), v)
        except Exception:
            # Soft-fail; keep runner resilient.
            continue

def _op_memory_search(params, env, ctx):
    # params are already resolved/merged by _op_custom (YAML in:/out: handled there).
    scope = str(params.get("scope", "private:chat"))
    query = str(params.get("query", ""))
    k = int(params.get("k", 5))
    items = ctx.memory.search(scope, query, k)
    text = "\n".join([it.get("text") or "" for it in items if it.get("text")])
    produced = {"items": items, "text": text}
    dotted_set(env, "memory.items", items)
    dotted_set(env, "memory.context", text)
    # Trace with core schema (graftable + strict): memory.op/v1
    scope_tag = (scope.split(":", 1)[0] if isinstance(scope, str) and ":" in scope else "private")
    _trace_message(
        env,
        Message.structured(
            "memory.op/v1",
            {
                "op": "search",
                "scope": scope_tag,
                "query": query,
                "top_k": k,
                "items": items,
            },
        ),
        channel="out",
        make_primary=True,
    )
    # Auxiliary text view (graftable): data.text/v1
    _trace_message(
        env,
        Message.structured("data.text/v1", {"text": text}),
        channel="out.text",
        make_primary=False,
    )
    return produced

def _op_memory_add(params, env, ctx):
    scope = str(params.get("scope", "private:chat"))
    text = params.get("text")
    data = params.get("json") or params.get("data")
    mid = ctx.memory.add(scope, text=str(text) if text is not None else None, data=data)
    produced = {"id": mid}
    scope_tag = (scope.split(":", 1)[0] if isinstance(scope, str) and ":" in scope else "private")
    _trace_message(
        env,
        Message.structured(
            "memory.op/v1",
            {
                "op": "write",
                "scope": scope_tag,
                "items": [{"id": mid, "text": str(text) if text is not None else None, "data": data}],
            },
        ),
    )
    return produced

def _op_memory_embed_add(params, env, ctx):
    """Add a text+embedding item to the optional vector store.

    Requires:
      - project.embedder
      - project.vector_store
    """
    if getattr(ctx, "embedder", None) is None or getattr(ctx, "vector_store", None) is None:
        raise RuntimeError("Vector store disabled. Enable [vector].enabled=true in blockbus.toml")
    scope = str(params.get("scope", "private:chat"))
    text = str(params.get("text") or "")
    meta = params.get("meta") if isinstance(params.get("meta"), dict) else None
    vec = ctx.embedder.embed(text)
    vid = ctx.vector_store.add(scope, text=text, vector=vec, meta=meta)
    produced = {"id": vid}
    _trace_message(env, Message.structured("memory.embed_op/v1", {"op": "embed_add", "scope": scope, "id": vid}))
    return produced

def _op_memory_embed_search(params, env, ctx):
    """Semantic search using the optional vector store."""
    if getattr(ctx, "embedder", None) is None or getattr(ctx, "vector_store", None) is None:
        raise RuntimeError("Vector store disabled. Enable [vector].enabled=true in blockbus.toml")
    scope = str(params.get("scope", "private:chat"))
    query = str(params.get("query", ""))
    k = int(params.get("k", 5))
    qv = ctx.embedder.embed(query)
    items = ctx.vector_store.search(scope, vector=qv, k=k)
    text = "\n".join([it.get("text") or "" for it in items if it.get("text")])
    produced = {"items": items, "text": text}
    dotted_set(env, "memory.embed_items", items)
    dotted_set(env, "memory.embed_context", text)
    _trace_message(env, Message.structured("memory.embed_op/v1", {"op": "embed_search", "scope": scope, "query": query, "top_k": k}))
    return produced

def _op_memory_hybrid_search(params, env, ctx):
    """Hybrid memory search: FTS + vector search (if enabled)."""
    scope = str(params.get("scope", "private:chat"))
    query = str(params.get("query", ""))
    k = int(params.get("k", 5))
    # 1) lexical
    lex = ctx.memory.search(scope, query, k)
    # 2) semantic (optional)
    sem = []
    if getattr(ctx, "embedder", None) is not None and getattr(ctx, "vector_store", None) is not None:
        try:
            qv = ctx.embedder.embed(query)
            sem = ctx.vector_store.search(scope, vector=qv, k=k)
        except Exception:
            sem = []
    produced = {"lexical": lex, "semantic": sem}
    ctx_lines = []
    for it in lex:
        t = it.get("text")
        if t:
            ctx_lines.append(str(t))
    for it in sem:
        t = it.get("text")
        if t and t not in ctx_lines:
            ctx_lines.append(str(t))
    produced["text"] = "\n".join(ctx_lines)
    dotted_set(env, "memory.hybrid", produced)
    _trace_message(env, Message.structured("memory.embed_op/v1", {"op": "hybrid_search", "scope": scope, "query": query, "top_k": k}))
    return produced

def _op_prompt_load(params, env, ctx):
    path = params.get("path") or params.get("file") or params.get("template_file")
    if not path:
        raise ValueError("prompt.load requires path")
    p = (ctx.root / path) if hasattr(ctx, "root") else Path(path)
    text = p.read_text(encoding="utf-8")
    produced = {"text": text}
    _trace_message(env, Message.structured("data.text/v1", {"text": text}), channel="out", make_primary=True)
    return produced

def _op_prompt_save(params, env, ctx):
    path = params.get("path") or params.get("file")
    from_env = params.get("from_env") or params.get("source")
    text = params.get("text")
    if text is None and from_env:
        text = dotted_get(env, str(from_env), "")
    if not path:
        raise ValueError("prompt.save requires path")
    p = (ctx.root / path) if hasattr(ctx, "root") else Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(text) if text is not None else "", encoding="utf-8")
    return {"ok": True}

def _op_prompt_compose(params, env, ctx):
    parts = params.get("parts", [])
    joiner = params.get("joiner", "")
    buf = []
    for part in parts if isinstance(parts, list) else []:
        if isinstance(part, str):
            buf.append(render_template(part, env))
            continue
        if isinstance(part, dict):
            if "env" in part:
                v = dotted_get(env, str(part.get("env")), "")
                if v is None:
                    v = ""
                buf.append(str(v))
                continue
            if "text" in part:
                buf.append(render_template(str(part.get("text") or ""), env))
                continue
            if "file" in part:
                fp = str(part.get("file"))
                p = (ctx.root / fp) if hasattr(ctx, "root") else Path(fp)
                try:
                    buf.append(p.read_text(encoding="utf-8"))
                except Exception:
                    buf.append("")
                continue
    # final
    text = str(joiner).join(buf)
    save_to = params.get("save_to")
    if save_to:
        p = (ctx.root / str(save_to)) if hasattr(ctx, "root") else Path(str(save_to))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    produced = {"text": text}
    _trace_message(env, Message.structured("data.text/v1", {"text": text}), channel="out", make_primary=True)
    return produced

def _op_prompt_edit(params, env, ctx):
    from_env = params.get("from_env") or params.get("source")
    text = params.get("text")
    if text is None and from_env:
        text = dotted_get(env, str(from_env), "")
    text = "" if text is None else str(text)
    repls = params.get("replacements") or params.get("replace") or []
    if isinstance(repls, dict):
        repls = [{"find": k, "replace": v} for k, v in repls.items()]
    if isinstance(repls, list):
        for r in repls:
            if not isinstance(r, dict):
                continue
            f = r.get("find")
            rp = r.get("replace", "")
            if f is None:
                continue
            text = text.replace(str(f), str(rp))
    save_to = params.get("save_to")
    if save_to:
        p = (ctx.root / str(save_to)) if hasattr(ctx, "root") else Path(str(save_to))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    produced = {"text": text}
    _trace_message(env, Message.structured("data.text/v1", {"text": text}), channel="out", make_primary=True)
    return produced

def _op_llm_prompt(params, env, ctx):
    from_env = params.get("from_env")
    template = params.get("template")
    template_file = params.get("template_file")
    if template_file:
        p = (ctx.root / template_file) if hasattr(ctx, "root") else Path(template_file)
        template = p.read_text(encoding="utf-8")
    if from_env:
        prompt = dotted_get(env, str(from_env), "")
        if prompt is None:
            prompt = ""
        prompt = str(prompt)
    else:
        if not template:
            raise ValueError("llm.prompt requires template/template_file or from_env")
        prompt = render_template(str(template), env)
    if not prompt:
        raise ValueError("llm.prompt requires template or template_file")
    # Profile selection (optional)
    profile = params.get("profile") or params.get("llm_profile")
    llm = None
    prof_cfg = None
    try:
        if hasattr(ctx, "get_llm"):
            llm = ctx.get_llm(str(profile)) if profile else ctx.get_llm(None)
        else:
            llm = getattr(ctx, "llm", None)
    except Exception:
        llm = getattr(ctx, "llm", None)
    try:
        if hasattr(ctx, "llm_profiles"):
            name = str(profile) if profile else getattr(ctx, "llm_default_profile", "default")
            prof_cfg = ctx.llm_profiles.get(name)
    except Exception:
        prof_cfg = None

    if "json_mode" in params:
        json_mode = bool(params.get("json_mode"))
    else:
        json_mode = bool(getattr(prof_cfg, "json_mode_default", False))


    max_tokens = int(params.get("max_tokens", getattr(prof_cfg, "max_output_tokens", 512)))
    temperature = float(params.get("temperature", getattr(prof_cfg, "temperature", 0.2)))
    if llm is None:
        raise RuntimeError("No LLM configured (provider=none)")
    res = llm.complete(prompt, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
    text = res.get("text","")
    dotted_set(env, "llm.prompt", prompt)
    dotted_set(env, "llm.text", text)
    if profile:
        dotted_set(env, "llm.profile", str(profile))
    produced = {"text": text, "prompt": prompt}
    _trace_message(env, Message.structured("llm.output/v1", {"text": (text if len(text) <= MAX_TRACE_TEXT else text[:MAX_TRACE_TEXT])}), channel="out", make_primary=True)
    return produced


def _op_llm_chat(params, env, ctx):
    """Chat-style LLM call.

    Supported inputs
    ---------------
    1) Explicit messages (recommended when you need full control):
        - messages: list[{role, content}]
        - from_env: dotted path containing such a list

    2) Convenience prompts (cross-provider safe):
        - system / system_prompt
        - machine / machine_prompt   (alias of system)
        - developer / developer_prompt (currently treated as system for widest compatibility)
        - user / user_prompt

    If `messages` is not provided, BlockBus will synthesize a messages[] list.
    """

    messages = params.get("messages")
    if messages is None and params.get("from_env"):
        messages = dotted_get(env, str(params.get("from_env")), None)

    # Convenience fields
    sys_txt = params.get("system") or params.get("system_prompt")
    mach_txt = params.get("machine") or params.get("machine_prompt")
    dev_txt = params.get("developer") or params.get("developer_prompt")
    user_txt = params.get("user") or params.get("user_prompt")

    # Profile selection (optional)
    profile = params.get("profile") or params.get("llm_profile")
    llm = None
    prof_cfg = None
    try:
        if hasattr(ctx, "get_llm"):
            llm = ctx.get_llm(str(profile)) if profile else ctx.get_llm(None)
        else:
            llm = getattr(ctx, "llm", None)
    except Exception:
        llm = getattr(ctx, "llm", None)
    try:
        if hasattr(ctx, "llm_profiles"):
            name = str(profile) if profile else getattr(ctx, "llm_default_profile", "default")
            prof_cfg = ctx.llm_profiles.get(name)
    except Exception:
        prof_cfg = None

    # Inject profile-provided system prompt only for convenience mode (no explicit messages/system fields).
    if messages is None:
        if sys_txt is None and mach_txt is None and dev_txt is None:
            try:
                ps = getattr(prof_cfg, "system", "") if prof_cfg is not None else ""
            except Exception:
                ps = ""
            if ps:
                sys_txt = ps

    # Determine json_mode default from profile when param absent.
    if "json_mode" in params:
        json_mode = bool(params.get("json_mode"))
    else:
        json_mode = bool(getattr(prof_cfg, "json_mode_default", False))

    if messages is None:
        synthesized = []
        for txt in (sys_txt, mach_txt, dev_txt):
            if txt is None:
                continue
            synthesized.append({"role": "system", "content": str(resolve_value(txt, env))})
        if user_txt is None:
            user_txt = "$input.text"
        synthesized.append({"role": "user", "content": str(resolve_value(user_txt, env))})
        messages = synthesized

    if not isinstance(messages, list):
        raise ValueError("llm.chat requires messages (list), from_env, or system/user prompts")

    resolved: List[Dict[str, str]] = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role", "user"))
        content = render_template(str(m.get("content", "")), env)
        # Map uncommon roles to safe defaults for OpenAI-compatible providers.
        if role == "developer":
            role = "system"
        resolved.append({"role": role, "content": content})


    max_tokens = int(params.get("max_tokens", getattr(prof_cfg, "max_output_tokens", 512)))
    temperature = float(params.get("temperature", getattr(prof_cfg, "temperature", 0.2)))
    if llm is None:
        raise RuntimeError("No LLM configured (provider=none)")

    # Duck-typed adapters.
    if hasattr(llm, "chat"):
        res = llm.chat(resolved, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
        text = res.get("text", "")
    else:
        prompt = "\n\n".join([f"{m['role'].upper()}: {m['content']}" for m in resolved])
        res = llm.complete(prompt, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)
        text = res.get("text", "")
    dotted_set(env, "llm.messages", resolved)
    dotted_set(env, "llm.text", text)
    if profile:
        dotted_set(env, "llm.profile", str(profile))
    produced = {"text": text, "messages": resolved}
    _trace_message(env, Message.structured("llm.output/v1", {"text": (text if len(text) <= MAX_TRACE_TEXT else text[:MAX_TRACE_TEXT])}), channel="out", make_primary=True)
    return produced

def _op_json_parse(params, env, ctx):
    source = str(params.get("source") or "llm.text")
    raw = dotted_get(env, source, "")
    ok_flag = params.get("ok_flag", "vars.json_ok")
    into = params.get("into", "vars.json")
    ok = False
    obj = None
    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
        ok = True
    except Exception:
        ok = False
    dotted_set(env, into, obj if ok else None)
    dotted_set(env, ok_flag, ok)
    return {"ok": ok, "json": obj if ok else None}


def _extract_text_from_message(m: Message) -> str:
    """Best-effort text extraction from a Message.

    This is intentionally heuristic and graftable:
    - Works with core schemas (llm.output/v1, tool.result/v1, error.report/v1)
    - Degrades gracefully for unknown schemas.
    """
    try:
        if m.payload.kind == "text":
            return str(m.payload.text or "")
        if m.payload.kind != "structured" or m.payload.structured is None:
            return ""
        s = m.payload.structured
        uri = getattr(s, "schema_uri", "")
        if uri == "llm.output/v1":
            return str(getattr(s, "text", "") or "")
        if uri == "tool.result/v1":
            r = getattr(s, "result", None)
            if isinstance(r, dict):
                if r.get("text") is not None:
                    return str(r.get("text"))
                if r.get("stdout") is not None:
                    return str(r.get("stdout"))
                if r.get("value") is not None and isinstance(r.get("value"), str):
                    return str(r.get("value"))
                if r.get("json") is not None:
                    try:
                        return json.dumps(r.get("json"), ensure_ascii=False)
                    except Exception:
                        return str(r.get("json"))
                return json.dumps(r, ensure_ascii=False)
            return str(r) if r is not None else ""
        if uri == "data.text/v1":
            try:
                # Extension schema: prefer an explicit text field.
                d = s.model_dump(by_alias=True, exclude_none=True)
                if isinstance(d, dict) and d.get("text") is not None:
                    return str(d.get("text"))
            except Exception:
                pass
            return str(getattr(s, "text", "") or "")
        if uri == "error.report/v1":
            return str(getattr(s, "message", "") or "")
        # Unknown structured schema: stringify conservatively
        try:
            d = s.model_dump(by_alias=True, exclude_none=True)
        except Exception:
            d = {"schema": uri}
        return json.dumps(d, ensure_ascii=False)
    except Exception:
        return ""


def _select_wire_from_bundle(env: Dict[str, Any], selector: Any) -> Any:
    """Select a message wire from the current MessageBundle (best-effort).

    Selector forms (all optional):
    - None/''/'primary'/'last' -> primary
    - 'out' / 'out.result' -> bundle channel
    - 'port:<name>' -> bundle channel
    """
    bb = env.get("_bb") or {}
    if not isinstance(bb, dict):
        bb = {}
        env["_bb"] = bb

    sel = "" if selector is None else str(selector)
    sel = sel.strip()
    if not sel or sel in ("primary", "last"):
        return bb.get("last_message")

    if sel.startswith("port:"):
        sel = sel.split(":", 1)[1].strip()
    byp = bb.get("last_by_port")
    if isinstance(byp, dict) and sel in byp:
        return byp.get(sel)
    return bb.get("last_message")


_PATH_TOKEN_RE = re.compile(r"([^\[\]]+)|(\[(\d+)\])")


def _safe_path_get(root: Any, path: str) -> Any:
    """Safe dotted-path extractor over dict/list trees.

    Supports:
    - dict keys: a.b.c
    - list indexing: items[0].name

    Does NOT support attribute access, wildcards, or code execution.
    """
    p = (path or "").strip()
    if not p:
        return root

    cur: Any = root
    for seg in p.split("."):
        seg = seg.strip()
        if not seg:
            raise KeyError("empty path segment")

        key_consumed = False
        for m in _PATH_TOKEN_RE.finditer(seg):
            key = m.group(1)
            idx = m.group(3)
            if key is not None and key != "":
                key_consumed = True
                if not isinstance(cur, dict) or key not in cur:
                    raise KeyError(key)
                cur = cur[key]
                continue
            if idx is not None:
                if not isinstance(cur, list):
                    raise KeyError(f"[{idx}]")
                i = int(idx)
                if i < 0 or i >= len(cur):
                    raise IndexError(i)
                cur = cur[i]
                continue
        if not key_consumed and "[" not in seg:
            raise KeyError(seg)
    return cur


def _to_json_compatible(x: Any) -> Any:
    """Convert arbitrary Python objects into JSON-serializable structures."""
    from ..schemas.core import StructuredBase  # local import to avoid cycles

    if x is None or isinstance(x, (bool, int, float, str)):
        return x

    if isinstance(x, Message):
        return x.to_wire()

    if isinstance(x, StructuredBase):
        try:
            return x.model_dump(by_alias=True, exclude_none=True)
        except Exception:
            return {"schema": getattr(x, "schema_uri", "unknown")}

    if isinstance(x, dict):
        out: dict[str, Any] = {}
        for k, v in x.items():
            out[str(k)] = _to_json_compatible(v)
        return out

    if isinstance(x, (list, tuple, set)):
        return [_to_json_compatible(v) for v in list(x)]

    try:
        return str(x)
    except Exception:
        return "<unserializable>"


def _op_transduce_to_text(params, env, ctx):
    """Transducer: extract a text view from the current MessageBundle.

    Inputs (optional)
    -----------------
    - input: bundle channel name (e.g. "out", "out.result"). Default: primary.
    - set_output: if true, also write the extracted text to `output.text`.

    Outputs
    -------
    - returns {"text": ...}
    - traces a graftable structured message: schema `data.text/v1`
    """
    ch = params.get("input") or params.get("channel")
    wire = None
    try:
        if isinstance(ch, str) and ch.strip():
            byp = (env.get("_bb") or {}).get("last_by_port")
            if isinstance(byp, dict):
                wire = byp.get(ch)
    except Exception:
        wire = None
    if wire is None:
        wire = (env.get("_bb") or {}).get("last_message")
    m = None
    try:
        if isinstance(wire, Message):
            m = wire
        elif isinstance(wire, dict):
            m = Message.from_wire(wire)
    except Exception:
        m = None

    text = _extract_text_from_message(m) if m is not None else ""
    if bool(params.get("set_output") or params.get("set_output_text")):
        dotted_set(env, "output.text", text)

    # Trace message (extension schema; safe to emit without registry).
    _trace_message(env, Message.structured("data.text/v1", {"text": text}), channel="out", make_primary=True)
    return {"text": text}



def _op_transduce_parse_json(params, env, ctx):
    """Transducer: parse a JSON string from the current MessageBundle into `data.json/v1`.

    Input selection is the same as `transduce.to_text`:
    - input: bundle channel name (e.g. "out", "out.result"). Default: primary.

    Behavior on parse failure (default: do not raise):
    - on_fail: "error"|"empty"|"raise"
      - error: emit `error.report/v1` as primary with details
      - empty: emit `data.json/v1` with {"value": null, "ok": false}
      - raise: raise ValueError

    Output:
    - traces `data.json/v1` on channel "out" (primary on success)
    """
    ch = params.get("input") or params.get("channel")
    on_fail = str(params.get("on_fail") or "error").lower()

    wire = None
    try:
        if isinstance(ch, str) and ch.strip():
            byp = (env.get("_bb") or {}).get("last_by_port")
            if isinstance(byp, dict):
                wire = byp.get(ch)
    except Exception:
        wire = None
    if wire is None:
        wire = (env.get("_bb") or {}).get("last_message")

    m = None
    try:
        if isinstance(wire, Message):
            m = wire
        elif isinstance(wire, dict):
            m = Message.from_wire(wire)
    except Exception:
        m = None

    s = _extract_text_from_message(m) if m is not None else ""
    s = s.strip()
    if not s:
        # Treat empty as failure
        if on_fail == "raise":
            raise ValueError("transduce.parse_json: empty input")
        if on_fail == "empty":
            _trace_message(env, Message.structured("data.json/v1", {"value": None, "ok": False}), channel="out", make_primary=True)
            return {"ok": False, "value": None}
        _trace_message(
            env,
            Message.structured(
                "error.report/v1",
                {
                    "error_code": "TRANSDUCE_PARSE_JSON_EMPTY",
                    "message": "transduce.parse_json: empty input",
                    "retryable": False,
                    "details": {"op": "transduce.parse_json"},
                },
            ),
            channel="out",
            make_primary=True,
        )
        return {"ok": False, "error": "empty"}

    # Prevent pathological inputs.
    if len(s) > MAX_JSON_TEXT_PARSE:
        if on_fail == "raise":
            raise ValueError("transduce.parse_json: input too large")
        if on_fail == "empty":
            _trace_message(env, Message.structured("data.json/v1", {"value": None, "ok": False, "error": "input too large"}), channel="out", make_primary=True)
            return {"ok": False, "value": None, "error": "input too large"}
        _trace_message(
            env,
            Message.structured(
                "error.report/v1",
                {
                    "error_code": "TRANSDUCE_PARSE_JSON_TOO_LARGE",
                    "message": "transduce.parse_json: input too large",
                    "retryable": False,
                    "details": {"op": "transduce.parse_json", "max_chars": MAX_JSON_TEXT_PARSE},
                },
            ),
            channel="out",
            make_primary=True,
        )
        return {"ok": False, "error": "too_large"}

    try:
        val = json.loads(s)
    except Exception as e:
        if on_fail == "raise":
            raise ValueError(f"transduce.parse_json: {e}")
        if on_fail == "empty":
            _trace_message(env, Message.structured("data.json/v1", {"value": None, "ok": False, "error": str(e)}), channel="out", make_primary=True)
            return {"ok": False, "value": None, "error": str(e)}
        _trace_message(
            env,
            Message.structured(
                "error.report/v1",
                {
                    "error_code": "TRANSDUCE_PARSE_JSON_INVALID",
                    "message": f"transduce.parse_json: {e}",
                    "retryable": False,
                    "details": {"op": "transduce.parse_json"},
                },
            ),
            channel="out",
            make_primary=True,
        )
        return {"ok": False, "error": str(e)}

    _trace_message(env, Message.structured("data.json/v1", {"value": val, "ok": True}), channel="out", make_primary=True)
    return {"ok": True, "value": val}


def _op_transduce_extract(params, env, ctx):
    """Transducer: extract a value from a MessageBundle and project it into a view.

    Params
    ------
    - path: dotted path with optional list indexing, e.g. "payload.structured.result.items[0].title".
      If missing/empty, the root object is used (stable message dict).
    - as: "data.text/v1" (default) or "data.json/v1"
    - input: optional bundle selector (same convention as transduce.to_text)
    - default: optional fallback if extraction fails
    - set_primary: whether to set the produced view message as primary (default: true)
    - emit_event: emit a transduce.extract event for UI inspection (default: true)

    Output
    ------
    - traces a view message on channel "out" (data.text/v1 or data.json/v1)
    - returns a dict with either {"text": ...} or {"value": ..., "ok": ...}
    """

    selector = params.get("input") or params.get("channel")
    path = str(params.get("path") or "").strip()
    as_uri = str(params.get("as") or "data.text/v1").strip() or "data.text/v1"
    set_primary = bool(params.get("set_primary", True))
    emit_event = bool(params.get("emit_event", True))
    has_default = "default" in (params or {})
    default_val = params.get("default") if has_default else ("" if as_uri == "data.text/v1" else None)

    wire = _select_wire_from_bundle(env, selector)
    m = None
    try:
        if isinstance(wire, Message):
            m = wire
        elif isinstance(wire, dict):
            m = Message.from_wire(wire)
    except Exception:
        m = None

    root_obj: Any = {}
    if m is not None:
        try:
            root_obj = {**m.core_dict(), **m.ext_dict()}
        except Exception:
            try:
                root_obj = m.to_wire()
            except Exception:
                root_obj = {}

    ok = True
    err = ""
    val: Any = None
    try:
        val = _safe_path_get(root_obj, path) if path else root_obj
    except Exception as e:
        ok = False
        err = str(e)
        val = default_val

    if as_uri == "data.json/v1":
        jv = _to_json_compatible(val)
        try:
            s = json.dumps(jv, ensure_ascii=False)
            if len(s) > MAX_OUTPUT_JSON_SERIALIZED:
                jv = {
                    "_bb_truncated": True,
                    "max_chars": MAX_OUTPUT_JSON_SERIALIZED,
                    "excerpt": s[:2000] + "…",
                }
                ok = False
                err = "value too large"
        except Exception:
            pass

        payload = {"value": jv, "ok": bool(ok)}
        if not ok and err:
            payload["error"] = err
        _trace_message(env, Message.structured("data.json/v1", payload), channel="out", make_primary=set_primary)

        if emit_event:
            bb = env.get("_bb") or {}
            _emit_event(env, {
                "type": "transduce.extract",
                "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "as": "data.json/v1",
                "path": path,
                "ok": bool(ok),
                "node_id": bb.get("current_node_id") if isinstance(bb, dict) else None,
            })
        return {"ok": bool(ok), "value": jv}

    # default: text view
    try:
        if val is None:
            txt = ""
        elif isinstance(val, str):
            txt = val
        elif isinstance(val, (dict, list)):
            txt = json.dumps(_to_json_compatible(val), ensure_ascii=False, indent=2)
        else:
            txt = str(val)
    except Exception:
        txt = "" if default_val is None else str(default_val)

    _trace_message(env, Message.structured("data.text/v1", {"text": txt}), channel="out", make_primary=set_primary)

    if emit_event:
        bb = env.get("_bb") or {}
        _emit_event(env, {
            "type": "transduce.extract",
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "as": "data.text/v1",
            "path": path,
            "ok": bool(ok),
            "node_id": bb.get("current_node_id") if isinstance(bb, dict) else None,
        })
    return {"text": txt}


def _resolve_tool_call(ctx, *, name: str | None, profile: str | None, args: dict) -> tuple[str, dict]:
    """Resolve a tool call (name/profile + args) using Project tool profiles (best-effort)."""
    tname = str(name or "")
    prof_name = str(profile or "")

    # Resolve profile -> tool name (project-level config).
    if prof_name and hasattr(ctx, "tool_profiles") and isinstance(getattr(ctx, "tool_profiles", None), dict):
        prof = getattr(ctx, "tool_profiles", {}).get(str(prof_name))
        if prof is not None and getattr(prof, "tool", ""):
            tname = str(getattr(prof, "tool"))

    if not tname:
        raise ValueError("tools.batch requires tool name (or profile mapping)")

    if not isinstance(args, dict):
        raise ValueError("tools.batch args must be dict")

    # Merge profile.state defaults (if any). Node args override.
    if prof_name and hasattr(ctx, "tool_profiles"):
        try:
            prof = getattr(ctx, "tool_profiles", {}).get(str(prof_name))
            st = getattr(prof, "state", None) if prof is not None else None
            if isinstance(st, dict) and st:
                merged = dict(st)
                merged.update(args)
                args = merged
        except Exception:
            pass

    return tname, args


def _op_tools_batch(params, env, ctx):
    """Builtin op: call multiple tools and optionally aggregate results (data.json/v1).

    This op is compositional: it does not "own" tools; it merely orchestrates
    ToolHub calls (like tools.call) with explicit tracing.

    Params
    ------
    - calls: list of {name, args, profile?, id?}
    - mode: sequential|parallel (default sequential)
    - parallel: max workers when mode=parallel (default 1, capped)
    - stop_on_error: stop early on first failure (default false). If true, forces sequential.
    - emit_per_item: trace tool.call/tool.result messages per item (default true)
    - aggregate: emit aggregated data.json/v1 message (default true)
    - set_primary: aggregate|last_result|none (default aggregate)
    - select_result_path: optional dotted path relative to tool.result payload for per-item summary

    Output
    ------
    - returns a dict with {ok, count, items, value?}
    - traces per-item tool.call/v1 + tool.result/v1
    - traces aggregate data.json/v1 on channel 'out' when enabled
    """
    if ctx is None or not hasattr(ctx, 'tools'):
        raise ValueError('tools.batch requires ctx.tools')

    calls = params.get('calls')
    if not isinstance(calls, list):
        raise ValueError('tools.batch calls must be a list')

    mode = str(params.get('mode') or 'sequential')
    stop_on_error = bool(params.get('stop_on_error', False))
    emit_per_item = bool(params.get('emit_per_item', True))
    aggregate = bool(params.get('aggregate', True))
    set_primary = str(params.get('set_primary') or 'aggregate')
    sel_path = params.get('select_result_path')
    sel_path = str(sel_path) if isinstance(sel_path, str) and sel_path.strip() else ''

    # Parallelism is optional and capped.
    parallel = int(params.get('parallel', 1) or 1)
    if parallel < 1:
        parallel = 1
    if parallel > 8:
        parallel = 8
    if stop_on_error:
        mode = 'sequential'

    def _one_call(idx: int, c: dict) -> dict:
        cid = c.get('id')
        cid = str(cid) if isinstance(cid, str) and cid.strip() else str(idx)
        name = c.get('name') or c.get('tool')
        profile = c.get('profile') or c.get('tool_profile')
        args = c.get('args') or {}
        if not isinstance(args, dict):
            args = {}

        t0 = time.perf_counter()
        ok = True
        err_code = ''
        err_msg = ''
        res = None

        try:
            tname, rargs = _resolve_tool_call(ctx, name=str(name) if name is not None else None, profile=str(profile) if profile is not None else None, args=args)
        except Exception as e:
            # Resolution errors are treated as call failures.
            ok = False
            tname = str(name or '')
            rargs = dict(args) if isinstance(args, dict) else {}
            err_code = 'tool.resolve'
            err_msg = str(e)

        # trace tool.call
        if emit_per_item:
            try:
                _trace_message(env, Message.structured('tool.call/v1', {'tool_name': str(tname), 'args': rargs}), channel=f'out.call.{cid}', make_primary=False)
                _trace_message(env, Message.structured('tool.call/v1', {'tool_name': str(tname), 'args': rargs}), channel='out.call', make_primary=False)
            except Exception:
                pass

        if ok:
            try:
                res = ctx.tools.call(str(tname), rargs)
            except Exception as e:
                ok = False
                err_code = 'tool.call'
                err_msg = str(e)
                res = None

        dt_ms = int((time.perf_counter() - t0) * 1000)

        # Build strict wrapper tool.result/v1.
        if ok:
            base_result = res if isinstance(res, dict) else {'value': res}
            wrapper_payload = {
                'tool_name': str(tname),
                'status': 'ok',
                'result': dict(base_result) if isinstance(base_result, dict) else {'value': base_result},
                'latency_ms': dt_ms,
            }
        else:
            wrapper_payload = {
                'tool_name': str(tname),
                'status': 'failed',
                'result': {'error': {'code': err_code or 'tool.failed', 'message': err_msg}},
                'latency_ms': dt_ms,
            }

        wrapper = Message.structured('tool.result/v1', wrapper_payload)

        if emit_per_item:
            try:
                _trace_message(env, wrapper, channel=f'out.result.{cid}', make_primary=False)
                _trace_message(env, wrapper, channel='out.result', make_primary=False)
            except Exception:
                pass

        # summary: stable, JSON-compatible
        summary_val = wrapper_payload.get('result')
        if sel_path:
            try:
                summary_val = _safe_path_get(wrapper_payload, sel_path)
            except Exception:
                summary_val = wrapper_payload.get('result')

        item = {
            'id': cid,
            'name': str(tname),
            'ok': bool(ok),
            'elapsed_ms': dt_ms,
            'result': _to_json_compatible(summary_val),
        }
        if not ok:
            item['error'] = {'code': err_code or 'tool.failed', 'message': err_msg}

        return {
            'idx': idx,
            'cid': cid,
            'ok': bool(ok),
            'wrapper': wrapper,
            'item': item,
        }

    # Execute calls.
    results: list[dict | None] = [None] * len(calls)

    if mode == 'parallel' and parallel > 1 and len(calls) > 1:
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            futs = []
            for i, c in enumerate(calls):
                if not isinstance(c, dict):
                    c = {'name': str(c)}
                futs.append(ex.submit(_one_call, i, c))
            for fut in as_completed(futs):
                try:
                    r = fut.result()
                except Exception as e:
                    # catastrophic error => synthesize failed item
                    r = {'idx': 0, 'cid': '0', 'ok': False, 'wrapper': Message.structured('tool.result/v1', {'tool_name': 'unknown', 'status': 'failed', 'result': {'error': {'code': 'tools.batch', 'message': str(e)}}, 'latency_ms': 0}), 'item': {'id': '0', 'name': 'unknown', 'ok': False, 'elapsed_ms': 0, 'result': None, 'error': {'code': 'tools.batch', 'message': str(e)}}}
                try:
                    results[int(r.get('idx', 0))] = r
                except Exception:
                    pass
    else:
        # sequential
        for i, c in enumerate(calls):
            if not isinstance(c, dict):
                c = {'name': str(c)}
            r = _one_call(i, c)
            results[i] = r
            if stop_on_error and not r.get('ok'):
                break

        # If stopped early, drop remaining calls.
        if stop_on_error:
            # truncate at first None
            out = []
            for r in results:
                if r is None:
                    break
                out.append(r)
            results = out

    # Collect
    items = []
    wrappers = []
    all_ok = True
    for r in results:
        if r is None:
            continue
        items.append(r['item'])
        wrappers.append(r.get('wrapper'))
        if not r.get('ok'):
            all_ok = False

    agg_value = {
        'ok': bool(all_ok),
        'count': int(len(items)),
        'items': items,
    }

    # Trace aggregate
    if aggregate:
        agg_msg = Message.structured('data.json/v1', {'value': agg_value, 'ok': bool(all_ok)})
        make_primary = (set_primary == 'aggregate')
        _trace_message(env, agg_msg, channel='out', make_primary=make_primary)
    else:
        agg_msg = None

    # Optionally set primary to last tool.result
    if set_primary == 'last_result' and wrappers:
        try:
            _trace_message(env, wrappers[-1], channel='out', make_primary=True)
        except Exception:
            pass

    # Remember convenience vars
    try:
        dotted_set(env, 'vars.tools_batch.items', items)
        dotted_set(env, 'vars.tools_batch.ok', bool(all_ok))
        dotted_set(env, 'vars.tools_batch.count', int(len(items)))
    except Exception:
        pass

    ret = {'ok': bool(all_ok), 'count': int(len(items)), 'items': items}
    if aggregate:
        ret['value'] = agg_value
    return ret

def _op_tools_call(params, env, ctx):
    profile = params.get("profile") or params.get("tool_profile")
    name = params.get("name") or params.get("tool")
    # Resolve profile -> tool name (project-level state/config)
    if profile and hasattr(ctx, "tool_profiles") and isinstance(getattr(ctx, "tool_profiles", None), dict):
        prof = getattr(ctx, "tool_profiles", {}).get(str(profile))
        if prof is not None and getattr(prof, "tool", ""):
            name = getattr(prof, "tool")
    if not name:
        raise ValueError("tools.call requires name (or profile)")

    args = params.get("args") or {}
    if not isinstance(args, dict):
        raise ValueError("tools.call args must be dict")

    # Merge profile.state defaults (if any). Node args override.
    if profile and hasattr(ctx, "tool_profiles"):
        try:
            prof = getattr(ctx, "tool_profiles", {}).get(str(profile))
            st = getattr(prof, "state", None) if prof is not None else None
            if isinstance(st, dict) and st:
                merged = dict(st)
                merged.update(args)
                args = merged
        except Exception:
            pass
    _trace_message(env, Message.structured("tool.call/v1", {"tool_name": str(name), "args": args}), channel="out.call")

    res = ctx.tools.call(str(name), args)
    dotted_set(env, "vars.tool_result", res)

    # Stable wrapper (always): tool.result/v1
    # IMPORTANT: ToolResultV1 is a strict core schema (extra=forbid).
    # Any diagnostic fields must live inside `result` (or be omitted).
    base_result = res if isinstance(res, dict) else {"value": res}
    wrapper_payload = {
        "tool_name": str(name),
        "status": "ok",
        "result": dict(base_result) if isinstance(base_result, dict) else {"value": base_result},
    }
    # Best-effort typed outputs (optional) using ToolSpec.outputs.
    typed_outs: list[tuple[str, Message]] = []
    out_kv: dict[str, object] = {}
    spec = None
    try:
        spec = ctx.tools.get_spec(str(name)) if hasattr(ctx, "tools") and hasattr(ctx.tools, "get_spec") else None
    except Exception:
        spec = None

    if isinstance(spec, dict):
        outs = spec.get("outputs")
        if isinstance(outs, list) and outs:
            # Parse once if any output is json_string.
            parsed_val = None
            parsed_ok = None
            for o in outs:
                if not isinstance(o, dict):
                    continue
                json_string = bool(o.get("json_string", False))
                if json_string and isinstance(res, str) and parsed_ok is None:
                    try:
                        parsed_val = json.loads(res)
                        parsed_ok = True
                    except Exception:
                        parsed_ok = False
                        parsed_val = None

            if parsed_ok is not None:
                # Store diagnostics under result._bb to preserve strict schema.
                try:
                    bb = wrapper_payload["result"].get("_bb")
                    if not isinstance(bb, dict):
                        bb = {}
                    bb["json_ok"] = bool(parsed_ok)
                    wrapper_payload["result"]["_bb"] = bb
                except Exception:
                    pass

            for o in outs:
                if not isinstance(o, dict):
                    continue
                oname = str(o.get("name") or "out")
                schemas = o.get("schemas") or []
                schema = str(schemas[0]) if isinstance(schemas, list) and schemas else ""
                val = parsed_val if bool(o.get("json_string", False)) and parsed_ok else res
                if schema and isinstance(val, (dict, list)):
                    try:
                        msg = Message.structured(schema, val)
                        # expose typed output in return dict (for state-based wiring)
                        k = oname
                        if k in ("result", "message"):
                            k = f"out_{k}"
                        out_kv[k] = val
                        channel = "out" if oname == "out" else f"out.{oname}"
                        typed_outs.append((channel, msg))
                    except Exception:
                        continue

    wrapper = Message.structured("tool.result/v1", wrapper_payload)
    _trace_message(env, wrapper, channel="out.result", make_primary=False)

    # Publish typed outputs (if any). Primary is channel="out" when present.
    primary: Message | None = None
    for ch, msg in typed_outs:
        is_primary = ch == "out" and primary is None
        if is_primary:
            primary = msg
        _trace_message(env, msg, channel=ch, make_primary=is_primary)
    if primary is None:
        # Fallback: wrapper is primary output.
        _trace_message(env, wrapper, channel="out", make_primary=True)
        msg_wire = wrapper.to_wire()
    else:
        msg_wire = primary.to_wire()

    ret = {"result": res, "message": msg_wire}
    # add typed outputs as top-level keys (best-effort)
    try:
        ret.update(out_kv)
    except Exception:
        pass
    return ret



# Built-in operator function table (for registry registration).
# These functions are executed through `_op_custom` so YAML `in:`/`out:` mappings apply uniformly.
def _op_input_normalize(params, env, ctx):
    normalize_input(env)
    return {}


def _op_input_user_text(params, env, ctx):
    """Set `input.text` from params and trace a primary data.text/v1 message.

    Params
    ------
    - text: the user prompt (alias: prompt)

    Effects
    -------
    - writes env['input']['text']
    - calls normalize_input(env)
    - traces a primary Message M: data.text/v1 on channel 'out'

    Notes
    -----
    This is intentionally separate from input.normalize (which remains a pure normalizer).
    """
    txt = params.get('text', None)
    if txt is None and 'prompt' in params:
        txt = params.get('prompt')
    if txt is None:
        txt = ''
    env.setdefault('input', {})
    env['input']['text'] = str(txt)
    normalize_input(env)
    _trace_message(
        env,
        Message.structured('data.text/v1', {'text': str(env.get('input', {}).get('text', ''))}),
        channel='out',
        make_primary=True,
    )
    return {'text': str(env.get('input', {}).get('text', ''))}


def _emit_event(env: Dict[str, Any], ev: Dict[str, Any]):
    bb = env.get('_bb')
    if isinstance(bb, dict):
        sink = bb.get('event_sink')
        if callable(sink):
            try:
                sink(ev)
            except Exception:
                pass


def _op_debug_tap(params, env, ctx):
    """Inspection op (pass-through): record/emit a tap without altering _bb.last_message.

    Params
    ------
    - label: human label for the tap
    - select: one of:
        * 'primary'
        * 'port:<name>'
        * 'schema:<uri>'
        * 'env:<dotted.path>'
    - show: one of:
        * 'text'
        * 'wire'
        * 'payload.<dotted>'
        * 'payload' (same as payload.)

    Output
    ------
    Returns a dict with a 'tap' key so callers can map it using out: if desired.
    """
    label = str(params.get('label') or 'tap')
    select = str(params.get('select') or 'primary')
    show = str(params.get('show') or 'text')

    bb = env.get('_bb')
    if not isinstance(bb, dict):
        bb = {}
        env['_bb'] = bb

    primary_before = bb.get('last_message')
    primary_port_before = bb.get('primary_port')

    picked = None
    picked_kind = 'none'

    def _msg_from_wire(w):
        try:
            if isinstance(w, Message):
                return w
            if isinstance(w, dict):
                return Message.from_wire(w)
        except Exception:
            return None
        return None

    if select == 'primary':
        picked = primary_before
        picked_kind = 'message'
    elif select.startswith('port:'):
        port = select.split(':', 1)[1].strip()
        byp = bb.get('last_by_port')
        if isinstance(byp, dict) and port in byp:
            picked = byp.get(port)
            picked_kind = 'message'
    elif select.startswith('schema:'):
        uri = select.split(':', 1)[1].strip()
        msgs = bb.get('last_messages')
        if isinstance(msgs, list):
            for w in reversed(msgs):
                m = _msg_from_wire(w)
                if m and m.payload.kind == 'structured' and m.payload.structured is not None:
                    if str(getattr(m.payload.structured, 'schema_uri', '')) == uri:
                        picked = w
                        picked_kind = 'message'
                        break
    elif select.startswith('env:'):
        path = select.split(':', 1)[1].strip()
        picked = dotted_get(env, path, None)
        picked_kind = 'env'

    excerpt = ''

    try:
        if picked_kind == 'message':
            m = _msg_from_wire(picked)
            if m is None:
                excerpt = ''
            else:
                if show == 'wire':
                    excerpt = json.dumps(m.to_wire(), ensure_ascii=False, indent=2)
                elif show == 'text':
                    excerpt = _extract_text_from_message(m)
                elif show.startswith('payload'):
                    if m.payload.kind == 'structured' and m.payload.structured is not None:
                        try:
                            payload_obj = m.payload.structured.model_dump(by_alias=True, exclude_none=True)
                        except Exception:
                            payload_obj = {'schema': getattr(m.payload.structured, 'schema_uri', 'unknown')}
                        path = show[len('payload'):]
                        if path.startswith('.'):
                            path = path[1:]
                        if path:
                            cur = payload_obj
                            for part in path.split('.'):
                                if not isinstance(cur, dict) or part not in cur:
                                    cur = None
                                    break
                                cur = cur.get(part)
                            payload_obj = cur
                        excerpt = payload_obj if isinstance(payload_obj, str) else json.dumps(payload_obj, ensure_ascii=False, indent=2)
                    else:
                        excerpt = ''
                else:
                    excerpt = json.dumps(m.to_wire(), ensure_ascii=False, indent=2)
        else:
            if show == 'wire':
                excerpt = json.dumps(picked, ensure_ascii=False, indent=2)
            elif show.startswith('payload'):
                obj = picked
                path2 = show[len('payload'):]
                if path2.startswith('.'):
                    path2 = path2[1:]
                if path2 and isinstance(obj, dict):
                    cur = obj
                    for part in path2.split('.'):
                        if not isinstance(cur, dict) or part not in cur:
                            cur = None
                            break
                        cur = cur.get(part)
                    obj = cur
                excerpt = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=2)
            else:
                excerpt = str(picked) if isinstance(picked, str) else json.dumps(picked, ensure_ascii=False, indent=2)
    except Exception:
        excerpt = ''

    if isinstance(excerpt, str) and len(excerpt) > 4000:
        excerpt = excerpt[:4000] + "\n…(truncated)"

    tap = {
        'label': label,
        'select': select,
        'show': show,
        'excerpt': excerpt,
        'ts': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
    }

    env.setdefault('debug', {})
    if isinstance(env.get('debug'), dict):
        dbg = env['debug']
        dbg['last_tap'] = tap
        taps = dbg.get('taps')
        if not isinstance(taps, list):
            taps = []
            dbg['taps'] = taps
        taps.append(tap)

    _emit_event(env, {
        'type': 'debug.tap',
        'ts': tap['ts'],
        'label': label,
        'select': select,
        'show': show,
        'excerpt': excerpt,
        'node_id': bb.get('current_node_id'),
    })

    # guarantee pass-through
    bb['last_message'] = primary_before
    bb['primary_port'] = primary_port_before
    return {'tap': tap}


def _op_output_text(params, env, ctx):
    """Sink op: write `output.text` from the current Message M (or a selected source).

    This op is intentionally minimal, UI-friendly, and **pass-through**:
    it does not change `_bb.last_message`.

    Params
    ------
    - select: 'primary' | 'port:<name>' | 'schema:<uri>' | 'env:<dotted.path>'
      (default: 'primary')
    - default: fallback text if nothing can be extracted (default: '')

    Effects
    -------
    - sets env.output.text
    - emits an `output.text` event for UI viewers
    """
    select = str(params.get('select') or 'primary')
    default = params.get('default', '')
    try:
        default = '' if default is None else str(default)
    except Exception:
        default = ''

    bb = env.get('_bb')
    if not isinstance(bb, dict):
        bb = {}
        env['_bb'] = bb

    primary_before = bb.get('last_message')
    primary_port_before = bb.get('primary_port')

    # Preserve any pre-existing state output.text (many flows export into output.text
    # via out bindings, then call output.text as a terminal sink).
    prior_state_output = dotted_get(env, 'output.text', None)

    picked = None
    picked_kind = 'none'

    def _msg_from_wire(w):
        try:
            if isinstance(w, Message):
                return w
            if isinstance(w, dict):
                return Message.from_wire(w)
        except Exception:
            return None
        return None

    if select == 'primary':
        picked = primary_before
        picked_kind = 'message'
    elif select.startswith('port:'):
        port = select.split(':', 1)[1].strip()
        byp = bb.get('last_by_port')
        if isinstance(byp, dict) and port in byp:
            picked = byp.get(port)
            picked_kind = 'message'
    elif select.startswith('schema:'):
        uri = select.split(':', 1)[1].strip()
        msgs = bb.get('last_messages')
        if isinstance(msgs, list):
            for w in reversed(msgs):
                m = _msg_from_wire(w)
                if m and m.payload.kind == 'structured' and m.payload.structured is not None:
                    if str(getattr(m.payload.structured, 'schema_uri', '')) == uri:
                        picked = w
                        picked_kind = 'message'
                        break
    elif select.startswith('env:'):
        path = select.split(':', 1)[1].strip()
        picked = dotted_get(env, path, None)
        picked_kind = 'env'

    text_out = default

    try:
        if picked_kind == 'message':
            m = _msg_from_wire(picked)
            if m is not None:
                text_out = _extract_text_from_message(m) or default
        else:
            if picked is None:
                text_out = default
            elif isinstance(picked, str):
                text_out = picked
            else:
                try:
                    import json as _json
                    text_out = _json.dumps(picked, ensure_ascii=False, indent=2)
                except Exception:
                    text_out = str(picked)
    except Exception:
        text_out = default

    # Backward-compatible fallback: if we couldn't extract anything useful from a
    # Message M, prefer a pre-existing env.output.text.
    try:
        if (
            picked_kind == 'message'
            and (text_out == default or text_out == '' or text_out is None)
            and prior_state_output is not None
            and str(prior_state_output) != ''
        ):
            text_out = str(prior_state_output)
    except Exception:
        pass

    env.setdefault('output', {})
    if isinstance(env.get('output'), dict):
        env['output']['text'] = str(text_out)

    excerpt = str(text_out)
    if len(excerpt) > 1000:
        excerpt = excerpt[:1000] + "\n…(truncated)"

    _emit_event(env, {
        'type': 'output.text',
        'ts': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
        'select': select,
        'excerpt': excerpt,
        'node_id': bb.get('current_node_id'),
    })

    # guarantee pass-through
    bb['last_message'] = primary_before
    bb['primary_port'] = primary_port_before
    return {'text': str(text_out)}


def _op_output_json(params, env, ctx):
    """Sink op: write `output.json` from the current Message M (or a selected source).

    This op mirrors output.text and is intentionally **pass-through**.

    Params
    ------
    - select: 'primary' | 'port:<name>' | 'schema:<uri>' | 'env:<dotted.path>'
      (default: 'primary')
    - overwrite: if false (default), preserve an existing output.json
    - default: fallback value if extraction fails (default: null)

    Effects
    -------
    - sets env.output.json (JSON-serializable)
    - emits an `output.json` event for UI viewers
    """
    select = str(params.get('select') or 'primary')
    overwrite = bool(params.get('overwrite', False))
    default = params.get('default', None)

    bb = env.get('_bb')
    if not isinstance(bb, dict):
        bb = {}
        env['_bb'] = bb

    primary_before = bb.get('last_message')
    primary_port_before = bb.get('primary_port')

    prior_state_output = dotted_get(env, 'output.json', None)
    if prior_state_output is not None and not overwrite:
        val = prior_state_output
    else:
        picked = None
        picked_kind = 'none'

        def _msg_from_wire(w):
            try:
                if isinstance(w, Message):
                    return w
                if isinstance(w, dict):
                    return Message.from_wire(w)
            except Exception:
                return None
            return None

        if select == 'primary':
            picked = primary_before
            picked_kind = 'message'
        elif select.startswith('port:'):
            port = select.split(':', 1)[1].strip()
            byp = bb.get('last_by_port')
            if isinstance(byp, dict) and port in byp:
                picked = byp.get(port)
                picked_kind = 'message'
        elif select.startswith('schema:'):
            uri = select.split(':', 1)[1].strip()
            msgs = bb.get('last_messages')
            if isinstance(msgs, list):
                for w in reversed(msgs):
                    m = _msg_from_wire(w)
                    if m and m.payload.kind == 'structured' and m.payload.structured is not None:
                        if str(getattr(m.payload.structured, 'schema_uri', '')) == uri:
                            picked = w
                            picked_kind = 'message'
                            break
        elif select.startswith('env:'):
            path = select.split(':', 1)[1].strip()
            picked = dotted_get(env, path, None)
            picked_kind = 'env'

        val = default
        try:
            if picked_kind == 'message':
                m = _msg_from_wire(picked)
                if m is None:
                    val = default
                elif m.payload.kind == 'structured' and m.payload.structured is not None:
                    uri = str(getattr(m.payload.structured, 'schema_uri', '') or '')
                    if uri == 'data.json/v1':
                        try:
                            val = getattr(m.payload.structured, 'value', None)
                        except Exception:
                            val = default
                    else:
                        try:
                            val = m.payload.structured.model_dump(by_alias=True, exclude_none=True)
                        except Exception:
                            val = {'schema': uri}
                elif m.payload.kind == 'text':
                    txt = str(m.payload.text or '').strip()
                    if txt and len(txt) <= MAX_JSON_TEXT_PARSE:
                        try:
                            val = json.loads(txt)
                        except Exception:
                            val = default
                    else:
                        val = default
                else:
                    try:
                        val = {**m.core_dict(), **m.ext_dict()}
                    except Exception:
                        val = default
            else:
                if isinstance(picked, str):
                    txt = picked.strip()
                    if txt and len(txt) <= MAX_JSON_TEXT_PARSE:
                        try:
                            val = json.loads(txt)
                        except Exception:
                            val = _to_json_compatible(picked)
                    else:
                        val = _to_json_compatible(picked)
                else:
                    val = _to_json_compatible(picked)
        except Exception:
            val = default

        val = _to_json_compatible(val)
        try:
            s = json.dumps(val, ensure_ascii=False)
            if len(s) > MAX_OUTPUT_JSON_SERIALIZED:
                val = {
                    '_bb_truncated': True,
                    'max_chars': MAX_OUTPUT_JSON_SERIALIZED,
                    'excerpt': s[:2000] + '…',
                }
        except Exception:
            pass

    env.setdefault('output', {})
    if isinstance(env.get('output'), dict):
        env['output']['json'] = val

    excerpt = None
    try:
        excerpt = json.dumps(val, ensure_ascii=False)
    except Exception:
        try:
            excerpt = str(val)
        except Exception:
            excerpt = ''
    if excerpt is None:
        excerpt = ''
    if len(excerpt) > 1000:
        excerpt = excerpt[:1000] + "\n…(truncated)"

    _emit_event(env, {
        'type': 'output.json',
        'ts': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
        'select': select,
        'excerpt': excerpt,
        'node_id': bb.get('current_node_id'),
    })

    bb['last_message'] = primary_before
    bb['primary_port'] = primary_port_before
    return {'value': val}

def _op_ingress_merge_text(params, env, ctx):
    """Merge text views from an ingress buffer into a single data.text/v1 message.

    This op is intended to be used with edges gated by `ingress.join`.

    Params
    ------
    - group: ingress group key (default: current node id)
    - order: explicit slot order (list[str])
    - sep: separator between merged parts (default: "\n\n")
    - include_labels: if true, prefix each part with "[slot] "
    - set_output: if true (default), write merged text to `output.text`
    - clear: if true (default), clear the ingress group after merging

    Output
    ------
    - traces `data.text/v1` as primary on channel "out"
    """
    bb = env.get("_bb") or {}
    ingress = bb.get("ingress")
    if not isinstance(ingress, dict):
        ingress = {}
        bb["ingress"] = ingress
        env["_bb"] = bb

    group = params.get("group") or bb.get("current_node_id") or "default"
    gkey = str(group)
    grp = ingress.get(gkey) if isinstance(ingress, dict) else None
    if not isinstance(grp, dict):
        grp = {}

    slots = grp.get("slots") if isinstance(grp, dict) else None
    if not isinstance(slots, dict):
        slots = {}

    order = params.get("order")
    if isinstance(order, list):
        order2 = [str(x) for x in order if str(x).strip()]
    else:
        req = grp.get("require") if isinstance(grp, dict) else None
        if isinstance(req, list) and req:
            order2 = [str(x) for x in req if str(x).strip()]
        else:
            order2 = sorted(list(slots.keys()))

    sep = params.get("sep")
    if not isinstance(sep, str):
        sep = "\n\n"

    include_labels = bool(params.get("include_labels", False))

    parts = []
    for slot in order2:
        wire = slots.get(slot)
        m = None
        try:
            if isinstance(wire, Message):
                m = wire
            elif isinstance(wire, dict):
                m = Message.from_wire(wire)
        except Exception:
            m = None
        t = _extract_text_from_message(m) if m is not None else ""
        if include_labels:
            parts.append(f"[{slot}] {t}")
        else:
            parts.append(t)

    text = sep.join([p for p in parts if p is not None])

    if bool(params.get("set_output", True) or params.get("set_output_text")):
        dotted_set(env, "output.text", text)

    _trace_message(env, Message.structured("data.text/v1", {"text": text}), channel="out", make_primary=True)

    if bool(params.get("clear", True)):
        try:
            if isinstance(ingress, dict) and gkey in ingress:
                del ingress[gkey]
        except Exception:
            pass

    dotted_set(env, "vars.ingress_merge.text", text)
    dotted_set(env, "vars.ingress_merge.group", gkey)
    dotted_set(env, "vars.ingress_merge.slots", list(order2))
    return {"text": text, "group": gkey, "slots": list(order2)}

def _op_ingress_merge_json(params, env, ctx):
    """Merge JSON views from an ingress buffer into a single data.json/v1 message.

    Intended usage: edges gated by `ingress.join` feed a merge node that calls
    ingress.merge_json.

    Params
    ------
    - group: ingress group key (default: current node id)
    - order: explicit slot order (list[str])
    - mode: "dict"|"list"|"slots" (default: "dict")
        - dict: shallow-merge dict values (later slots override earlier)
        - list: list of values in order
        - slots: {"slot": value, ...}
    - set_output: if true (default), write merged value to `output.json`
    - clear: if true (default), clear the ingress group after merge

    Output
    ------
    - traces `data.json/v1` as primary on channel "out"
    """
    bb = env.get("_bb") or {}
    ingress = bb.get("ingress")
    if not isinstance(ingress, dict):
        ingress = {}
        bb["ingress"] = ingress
        env["_bb"] = bb

    group = params.get("group") or bb.get("current_node_id") or "default"
    gkey = str(group)
    grp = ingress.get(gkey) if isinstance(ingress, dict) else None
    if not isinstance(grp, dict):
        grp = {}

    slots = grp.get("slots") if isinstance(grp, dict) else None
    if not isinstance(slots, dict):
        slots = {}

    order = params.get("order")
    if isinstance(order, list):
        order2 = [str(x) for x in order if str(x).strip()]
    else:
        req = grp.get("require") if isinstance(grp, dict) else None
        if isinstance(req, list) and req:
            order2 = [str(x) for x in req if str(x).strip()]
        else:
            order2 = sorted(list(slots.keys()))

    mode = str(params.get("mode") or "dict").lower().strip()
    if mode not in ("dict", "list", "slots"):
        mode = "dict"

    def _msg_from_wire(w):
        try:
            if isinstance(w, Message):
                return w
            if isinstance(w, dict):
                return Message.from_wire(w)
        except Exception:
            return None
        return None

    def _extract_json_from_message(m: Optional[Message]) -> Any:
        if m is None:
            return None
        try:
            if m.payload.kind == "structured" and m.payload.structured is not None:
                uri = str(getattr(m.payload.structured, "schema_uri", "") or "")
                if uri == "data.json/v1":
                    return getattr(m.payload.structured, "value", None)
                # For other structured schemas, best-effort model_dump.
                try:
                    return m.payload.structured.model_dump()
                except Exception:
                    pass
            if m.payload.kind == "text":
                # best-effort: parse if it looks like JSON
                s = str(m.payload.text or "").strip()
                if s and (s.startswith("{") or s.startswith("[")):
                    try:
                        return json.loads(s)
                    except Exception:
                        return s
        except Exception:
            return None
        return None

    values_by_slot: Dict[str, Any] = {}
    for slot in order2:
        wire = slots.get(slot)
        m = _msg_from_wire(wire)
        values_by_slot[slot] = _extract_json_from_message(m)

    merged: Any
    if mode == "slots":
        merged = values_by_slot
    elif mode == "list":
        merged = [values_by_slot.get(s) for s in order2]
    else:
        out: Dict[str, Any] = {}
        for s in order2:
            v = values_by_slot.get(s)
            if isinstance(v, dict):
                out.update(v)
            else:
                out[s] = v
        merged = out

    if bool(params.get("set_output", True) or params.get("set_output_json")):
        dotted_set(env, "output.json", merged)

    _trace_message(env, Message.structured("data.json/v1", {"value": merged, "ok": True}), channel="out", make_primary=True)

    if bool(params.get("clear", True)):
        try:
            if isinstance(ingress, dict) and gkey in ingress:
                del ingress[gkey]
        except Exception:
            pass

    dotted_set(env, "vars.ingress_merge.json", merged)
    dotted_set(env, "vars.ingress_merge.group", gkey)
    dotted_set(env, "vars.ingress_merge.slots", list(order2))
    dotted_set(env, "vars.ingress_merge.mode", mode)
    return {"value": merged, "group": gkey, "slots": list(order2), "mode": mode}




BUILTIN_OPS = {
    "input.normalize": _op_input_normalize,
    "input.user_text": _op_input_user_text,
    "memory.search": _op_memory_search,
    "memory.add": _op_memory_add,
    "memory.embed_add": _op_memory_embed_add,
    "memory.embed_search": _op_memory_embed_search,
    "memory.hybrid_search": _op_memory_hybrid_search,
    "prompt.load": _op_prompt_load,
    "prompt.save": _op_prompt_save,
    "prompt.compose": _op_prompt_compose,
    "prompt.edit": _op_prompt_edit,
    "llm.prompt": _op_llm_prompt,
    "llm.chat": _op_llm_chat,
    "guards.json_parse": _op_json_parse,
    "debug.tap": _op_debug_tap,
    "transduce.to_text": _op_transduce_to_text,
    "transduce.parse_json": _op_transduce_parse_json,
    "transduce.extract": _op_transduce_extract,
    "tools.call": _op_tools_call,
    "tools.batch": _op_tools_batch,
    "ingress.merge_text": _op_ingress_merge_text,
    "ingress.merge_json": _op_ingress_merge_json,
    "output.text": _op_output_text,
    "output.json": _op_output_json,
}
def _exec_flow(op: str, params: Dict[str, Any], env: Dict[str, Any], ctx):
    if op == "flow.if":
        cond = str(params.get("cond","False"))
        if safe_eval(cond, env):
            for st in params.get("then", []):
                exec_step(st, env, ctx)
        else:
            for st in params.get("else", []):
                exec_step(st, env, ctx)
        return
    if op in ("flow.while","flow.until"):
        cond = str(params.get("cond","False"))
        max_iter = int(params.get("max_iter", 10))
        body = params.get("do", [])
        for i in range(max_iter):
            ok = safe_eval(cond, env)
            if op == "flow.until":
                if ok:
                    break
            else:
                if not ok:
                    break
            dotted_set(env, "vars.loop_i", i)
            for st in body:
                exec_step(st, env, ctx)
        return
    if op == "flow.repeat":
        n = int(resolve_value(params.get("times", 1), env))
        body = params.get("do", [])
        for i in range(max(0, n)):
            dotted_set(env, "vars.loop_i", i)
            for st in body:
                exec_step(st, env, ctx)
        return
    if op == "flow.foreach":
        over = params.get("over")
        as_name = params.get("as", "item")
        body = params.get("do", [])
        items = resolve_value(over, env)
        if items is None:
            items = []
        if not isinstance(items, list):
            raise ValueError("flow.foreach expects list")
        for i, it in enumerate(items):
            dotted_set(env, f"vars.{as_name}", it)
            dotted_set(env, "vars.loop_i", i)
            for st in body:
                exec_step(st, env, ctx)
        return

    if op == "flow.parallel":
        raise RuntimeError("flow.parallel must be lowered to kernel.parallel_* before execution (compiler/regime-2 lowerer bug)")

    if op == "flow.fanin":
        raise RuntimeError("flow.fanin must be lowered to kernel.fanin before execution (compiler/regime-2 lowerer bug)")

    raise ValueError(f"Unknown flow op: {op}")
