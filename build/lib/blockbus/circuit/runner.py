from __future__ import annotations
from typing import Any, Dict, Optional, Tuple, Union

from .loader import CircuitSpec
from .expr import safe_eval
from ..utils import dotted_set, dotted_get, deep_copy
from ..core.kernel import RuntimeKernel
from .compile import compile_circuit
from .runtime_execute import exec_ir_node, normalize_input


def run_circuit(
    project,
    spec: CircuitSpec,
    *,
    input_text: str,
    state: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, Any]] = None,  # legacy alias
    copy_state: bool = True,
    event_sink: Optional[Any] = None,
    return_state: bool = False,
    edge_strategy: str = "first",
    emit_legacy_edge_fire: bool = False,
) -> Union[str, Tuple[str, Dict[str, Any]]]:
    """Run a circuit (Regime 1).

    - `state=` is the mutable run mapping.
    - `env=` is a legacy alias.
    - By default we copy the provided mapping (copy_state=True) to avoid surprising callers.
    - Set `copy_state=False` (and provide `state=`) to capture the final state after execution.
    """
    ctx = project

    # Allow YAML to import Python modules that register operators via @op(...)
    if getattr(spec, "uses", None):
        try:
            ctx.ops.import_modules(list(spec.uses))
            # sync any @op-registered functions into this project registry
            try:
                from ..ops.registry import GLOBAL_OPS
                for _name, meta in GLOBAL_OPS.list().items():
                    if ctx.ops.get(meta.name) is None:
                        ctx.ops.register_meta(meta)
            except Exception:
                pass
        except Exception:
            # Soft-fail: circuit can still run without those ops.
            pass

    if state is not None and env is not None:
        raise ValueError("pass only one of state= or env=")

    base = state if state is not None else env
    if base is None:
        e = {}
    else:
        e = deep_copy(base) if copy_state else base
    e.setdefault("_bb", {})
    e["_bb"]["ctx"] = ctx
    e.setdefault("vars", {})
    e.setdefault("memory", {})
    e.setdefault("llm", {})
    e.setdefault("output", {})
    e.setdefault("trace", [])
    dotted_set(e, "input.text", input_text)
    normalize_input(e)

    graph = compile_circuit(spec)
    kernel = RuntimeKernel(
        eval_edge=lambda cond, env2: bool(safe_eval(cond, env2)),
        event_sink=event_sink,
        edge_strategy=edge_strategy,
        emit_legacy_edge_fire=emit_legacy_edge_fire,
    )

    kernel.run(graph, env=e, ctx=ctx, execute_node=exec_ir_node)

    out = dotted_get(e, "output.text", None)
    if out is None:
        out = dotted_get(e, "llm.text", "") or ""
    out_s = str(out)
    if return_state:
        return out_s, e
    return out_s


async def run_circuit_async(
    project,
    spec: CircuitSpec,
    *,
    input_text: str,
    state: Optional[Dict[str, Any]] = None,
    env: Optional[Dict[str, Any]] = None,  # legacy alias
    copy_state: bool = True,
    event_sink: Optional[Any] = None,
    return_state: bool = False,
    edge_strategy: str = "first",
    emit_legacy_edge_fire: bool = False,
) -> Union[str, Tuple[str, Dict[str, Any]]]:
    """Async variant of :func:`run_circuit`.

    The graph scheduling remains deterministic; this only allows ops to be async.
    """
    ctx = project

    if getattr(spec, "uses", None):
        try:
            ctx.ops.import_modules(list(spec.uses))
            try:
                from ..ops.registry import GLOBAL_OPS
                for _name, meta in GLOBAL_OPS.list().items():
                    if ctx.ops.get(meta.name) is None:
                        ctx.ops.register_meta(meta)
            except Exception:
                pass
        except Exception:
            pass

    if state is not None and env is not None:
        raise ValueError("pass only one of state= or env=")
    base = state if state is not None else env
    if base is None:
        e = {}
    else:
        e = deep_copy(base) if copy_state else base
    e.setdefault("_bb", {})
    e["_bb"]["ctx"] = ctx
    e.setdefault("vars", {})
    e.setdefault("memory", {})
    e.setdefault("llm", {})
    e.setdefault("output", {})
    e.setdefault("trace", [])
    dotted_set(e, "input.text", input_text)
    normalize_input(e)

    graph = compile_circuit(spec)
    kernel = RuntimeKernel(
        eval_edge=lambda cond, env2: bool(safe_eval(cond, env2)),
        event_sink=event_sink,
        edge_strategy=edge_strategy,
        emit_legacy_edge_fire=emit_legacy_edge_fire,
    )
    await kernel.run_async(graph, env=e, ctx=ctx, execute_node=exec_ir_node)

    out = dotted_get(e, "output.text", None)
    if out is None:
        out = dotted_get(e, "llm.text", "") or ""
    out_s = str(out)
    if return_state:
        return out_s, e
    return out_s
