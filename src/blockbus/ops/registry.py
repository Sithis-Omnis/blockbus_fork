from __future__ import annotations

"""Operator registry for Circuit DSL.

Goal: let users declare custom operators in Python and call them from YAML circuits.

Key features
------------
- `@op("bio.brain.simulate")` registers an operator.
- Optional type hints allow BlockBus to infer an *I/O contract*:
  - input schema (JSON Schema)
  - output schema (JSON Schema)
  - runtime validators (Pydantic TypeAdapter)

Why it matters
--------------
This gives you a pragmatic bridge between:
- "low-code" YAML circuits
- and "escape hatch" Python operators

without turning the whole library into a tool-centric framework.

Operator calling convention
---------------------------
Operator functions are called as:

    fn(params, state, ctx)

- `params` is either:
  - a dict (default), or
  - a validated/typed object if you annotate the first parameter.
- `state` is the mutable run state dict (legacy name: env).
- `ctx` is the Project (for access to LLM, memory, tools, etc.).

Return value
------------
Operators should return a dict. Common keys:
- `set`: mapping dotted-path -> value (writes into state)
- `emit`: list[step] extra circuit steps to execute
- `result`: arbitrary JSON-able value

The runner's `out:` mapping (in YAML) can map `result` (or any returned keys)
into state.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Iterator
import importlib

from pydantic import BaseModel

from .spec import OpSpec, infer_spec_from_callable
from blockbus.utils import entrypoint_is_allowed, entrypoint_dist_name
from blockbus.packs.provenance import OriginRef

OpFn = Callable[[Any, Dict[str, Any], Any], Any]


@dataclass
class OpMeta:
    name: str
    fn: OpFn
    doc: str = ""
    spec: Optional[OpSpec] = None
    # Legacy/broad kind (builtin | plugin | local). Not relied upon by semantics.
    origin: str = "plugin"
    module: Optional[str] = None
    # Provenance (v28-D1): who provided this op.
    origin_dist: str = ""
    origin_group: str = ""
    origin_ep_name: str = ""
    # Runtime validators (may be None if spec not available)
    input_adapter: Any = None
    output_adapter: Any = None
    input_type: Any = None
    output_type: Any = None

    def dump_spec(self) -> Optional[Dict[str, Any]]:
        return self.spec.model_dump() if self.spec else None


class OperatorRegistry:
    def __init__(self):
        self._ops: Dict[str, OpMeta] = {}
        self._origin_stack: list[OriginRef] = []

    @contextmanager
    def origin_context(self, *, dist: str = "", group: str = "", ep_name: str = "") -> Iterator[None]:
        """Temporarily set default provenance for nested `register()` calls."""
        self._origin_stack.append(OriginRef(dist=str(dist or ""), group=str(group or ""), ep_name=str(ep_name or "")))
        try:
            yield
        finally:
            if self._origin_stack:
                self._origin_stack.pop()

    def _current_origin(self) -> OriginRef:
        if self._origin_stack:
            return self._origin_stack[-1]
        # Default for "local" registrations.
        return OriginRef(dist="local", group="local", ep_name="")

    def register(
        self,
        name: str,
        fn: OpFn,
        *,
        spec: Optional[OpSpec] = None,
        infer: bool = True,
        origin_dist: Optional[str] = None,
        origin_group: Optional[str] = None,
        origin_ep_name: Optional[str] = None,
    ) -> OpFn:
        doc = (fn.__doc__ or "").strip()
        meta = OpMeta(
            name=name,
            fn=fn,
            doc=doc,
            origin="plugin",
            module=getattr(fn, "__module__", None),
        )

        cur = self._current_origin()
        meta.origin_dist = str(origin_dist if origin_dist is not None else cur.dist)
        meta.origin_group = str(origin_group if origin_group is not None else cur.group)
        meta.origin_ep_name = str(origin_ep_name if origin_ep_name is not None else cur.ep_name)

        if spec is not None:
            meta.spec = spec
            # If spec is provided, we do not build adapters unless user asked.
            # (They can still provide typed hints and set infer=True)

        if infer and meta.spec is None:
            try:
                inferred, adapters = infer_spec_from_callable(name, fn)
                meta.spec = inferred
                meta.input_adapter = adapters.input_adapter
                meta.output_adapter = adapters.output_adapter
                meta.input_type = adapters.input_type
                meta.output_type = adapters.output_type
            except Exception:
                # Keep spec None; caller can still run the op.
                meta.spec = None

        self._ops[name] = meta
        return fn

    def register_meta(self, meta: OpMeta) -> None:
        if meta.module is None:
            meta.module = getattr(meta.fn, "__module__", None)
        # Fill missing provenance best-effort.
        cur = self._current_origin()
        if not getattr(meta, "origin_dist", ""):
            meta.origin_dist = cur.dist
        if not getattr(meta, "origin_group", ""):
            meta.origin_group = cur.group
        if not getattr(meta, "origin_ep_name", ""):
            meta.origin_ep_name = cur.ep_name
        self._ops[meta.name] = meta

    def get(self, name: str) -> Optional[OpFn]:
        meta = self._ops.get(name)
        return meta.fn if meta else None

    def get_meta(self, name: str) -> Optional[OpMeta]:
        return self._ops.get(name)

    def list(self) -> Dict[str, OpMeta]:
        return dict(self._ops)

    def specs(self) -> Dict[str, OpSpec]:
        out: Dict[str, OpSpec] = {}
        for k, v in self._ops.items():
            if v.spec:
                out[k] = v.spec
        return out

    def import_modules(self, modules: list[str]) -> None:
        for m in modules:
            if not m:
                continue
            importlib.import_module(m)

    def load_entrypoints(self, group: str = "blockbus.ops", *, allow: Optional[list[str]] = None) -> None:
        """Load operators from Python entrypoints.

        Optional: packages can expose operators via:

        [project.entry-points."blockbus.ops"]
        myops = "mypkg.ops:register"

        Where `register(registry)` registers operators.
        """
        try:
            from importlib.metadata import entry_points
        except Exception:
            return
        try:
            eps = entry_points()
            candidates = eps.select(group=group) if hasattr(eps, "select") else eps.get(group, [])
        except Exception:
            return
        for ep in candidates:
            if not entrypoint_is_allowed(ep, allow):
                continue
            dist = entrypoint_dist_name(ep) or ""
            epn = str(getattr(ep, "name", "") or "")
            with self.origin_context(dist=dist, group=group, ep_name=epn):
                try:
                    obj = ep.load()
                    if callable(obj):
                        try:
                            obj(self)
                        except TypeError:
                            # Might be a direct operator callable.
                            self.register(epn, obj, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                except Exception:
                    continue


# Global singleton used by decorator.
GLOBAL_OPS = OperatorRegistry()


def op(name: str, *, spec: Optional[OpSpec] = None, infer: bool = True) -> Callable[[OpFn], OpFn]:
    """Decorator to register a circuit operator under a dot-name.

    - `spec=` can be used to provide an explicit OpSpec.
    - `infer=True` (default) will infer a spec from type hints if no spec is provided.

    Example:

    ```python
    from pydantic import BaseModel
    from blockbus.ops import op

    class BrainSimIn(BaseModel):
        n: int = 10

    class BrainSimOut(BaseModel):
        neurons: int

    @op("bio.brain.simulate")
    def simulate(p: BrainSimIn, env, ctx) -> BrainSimOut:
        return BrainSimOut(neurons=p.n)
    ```
    """

    def _decorator(fn: OpFn) -> OpFn:
        GLOBAL_OPS.register(name, fn, spec=spec, infer=infer)
        return fn

    return _decorator
