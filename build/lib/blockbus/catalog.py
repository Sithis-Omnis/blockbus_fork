from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Optional, Type, Iterator
from pydantic import ValidationError

from .utils import entrypoint_is_allowed, entrypoint_dist_name
from .packs.provenance import OriginRef

from .schemas.core import (
    StructuredBase,
    StructuredPayload,
    StructuredUnknown,
    # canonical URIs:
    LlmPromptRequestV1,
    LlmOutputV1,
    ToolCallV1,
    ToolResultV1,
    PolicyDecisionV1,
    ClaimsPackV1,
    ModulationDeltaV1,
    MemoryOpV1,
    ControlSignalV1,
    ErrorReportV1,
    DataTextV1,
    DataJsonV1,
    # PVM-lite:
    ObsV1,
    EvidV1,
    ActV1,
    DecisionV1,
    MetricV1,
    PerspectiveV1,
)


class SchemaRegistry:
    """Registry of `schema_uri -> Pydantic model`.

    Core schemas are registered by default. You can register your own payload
    schemas to extend the system without changing the runtime.

    v28-D1 adds *provenance metadata* (dist/group/entrypoint) for audit/UI.
    It is purely informational and must not change semantics.
    """

    def __init__(self) -> None:
        self._models: Dict[str, Type[StructuredBase]] = {}
        self._origins: Dict[str, OriginRef] = {}
        self._origin_stack: list[OriginRef] = []
        self._register_core()

    @contextmanager
    def origin_context(self, *, dist: str = "", group: str = "", ep_name: str = "") -> Iterator[None]:
        self._origin_stack.append(OriginRef(dist=str(dist or ""), group=str(group or ""), ep_name=str(ep_name or "")))
        try:
            yield
        finally:
            if self._origin_stack:
                self._origin_stack.pop()

    def _current_origin(self) -> OriginRef:
        if self._origin_stack:
            return self._origin_stack[-1]
        return OriginRef(dist="local", group="local", ep_name="")

    def _register_core(self) -> None:
        core = [
            LlmPromptRequestV1,
            LlmOutputV1,
            ToolCallV1,
            ToolResultV1,
            PolicyDecisionV1,
            ClaimsPackV1,
            ModulationDeltaV1,
            MemoryOpV1,
            ControlSignalV1,
            ErrorReportV1,
            DataTextV1,
            DataJsonV1,
            ObsV1,
            EvidV1,
            ActV1,
            DecisionV1,
            MetricV1,
            PerspectiveV1,
        ]
        for m in core:
            self.register(m, origin_dist="blockbus", origin_group="builtin", origin_ep_name="")

    def register(
        self,
        model: Type[StructuredBase],
        *,
        origin_dist: Optional[str] = None,
        origin_group: Optional[str] = None,
        origin_ep_name: Optional[str] = None,
    ) -> None:
        schema_uri = model.model_fields["schema_uri"].default
        uri = str(schema_uri)
        self._models[uri] = model

        cur = self._current_origin()
        dist = str(origin_dist if origin_dist is not None else cur.dist)
        group = str(origin_group if origin_group is not None else cur.group)
        epn = str(origin_ep_name if origin_ep_name is not None else cur.ep_name)
        self._origins[uri] = OriginRef(dist=dist, group=group, ep_name=epn)

    def origin_for(self, schema_uri: str) -> OriginRef:
        return self._origins.get(str(schema_uri), OriginRef(dist="", group="", ep_name=""))

    def knows(self, schema_uri: str) -> bool:
        return schema_uri in self._models

    def list_uris(self) -> list[str]:
        """Return a sorted list of registered schema URIs."""
        return sorted(self._models.keys())

    def list_items(self) -> list[dict]:
        """Return list of {uri, origin} objects (for UI/catalog)."""
        out = []
        for uri in self.list_uris():
            out.append({"uri": uri, "origin": self.origin_for(uri).to_obj()})
        return out

    def model_for(self, schema_uri: str) -> Optional[Type[StructuredBase]]:
        return self._models.get(schema_uri)

    def parse_structured(self, obj: Dict[str, Any]) -> StructuredPayload:
        """Parse a dict into a *core* structured payload.

        This is strict by design: unknown schemas raise.
        """
        v = self.validate(obj)
        # `validate()` returns StructuredBase; narrow it for callers.
        return v  # type: ignore[return-value]

    def validate(self, obj: Dict[str, Any]) -> StructuredBase:
        """Validate and return a concrete model instance for its schema."""
        schema_uri = obj.get("schema")
        if not isinstance(schema_uri, str):
            raise ValidationError.from_exception_data(
                title="SchemaRegistry",
                line_errors=[{
                    "type": "value_error",
                    "loc": ("schema",),
                    "msg": "Missing or non-string `schema`",
                    "input": schema_uri,
                }],
            )
        model = self.model_for(schema_uri)
        if model is None:
            raise ValidationError.from_exception_data(
                title="SchemaRegistry",
                line_errors=[{
                    "type": "value_error",
                    "loc": ("schema",),
                    "msg": f"Unknown schema '{schema_uri}'",
                    "input": schema_uri,
                }],
            )
        return model.model_validate(obj)

    def validate_or_unknown(self, obj: Dict[str, Any]) -> StructuredBase:
        """Validate known schemas, otherwise preserve as StructuredUnknown."""
        schema_uri = obj.get("schema")
        if not isinstance(schema_uri, str):
            raise ValidationError.from_exception_data(
                title="SchemaRegistry",
                line_errors=[{
                    "type": "value_error",
                    "loc": ("schema",),
                    "msg": "Missing or non-string `schema`",
                    "input": schema_uri,
                }],
            )
        model = self.model_for(schema_uri)
        if model is None:
            return StructuredUnknown.model_validate(obj)
        return model.model_validate(obj)


    def load_entrypoints(self, group: str = "blockbus.schemas", *, allow: Optional[list[str]] = None) -> None:
        """Load schema packs from Python entry points.

        Entry point contract (best-effort):
        - the entry may be a StructuredBase subclass (registered directly), OR
        - a callable that either:
            * accepts (registry) and registers models, OR
            * returns an iterable of models to register.

        Failures are swallowed; schema packs are optional.
        """
        try:
            from importlib import metadata as im
        except Exception:
            return

        try:
            eps = im.entry_points()
            group_eps = eps.select(group=group) if hasattr(eps, "select") else eps.get(group, [])
        except Exception:
            return

        for ep in list(group_eps or []):
            if not entrypoint_is_allowed(ep, allow):
                continue
            dist = entrypoint_dist_name(ep) or ""
            epn = str(getattr(ep, "name", "") or "")
            with self.origin_context(dist=dist, group=group, ep_name=epn):
                try:
                    obj = ep.load()
                except Exception:
                    continue

                # Model class
                try:
                    if isinstance(obj, type) and issubclass(obj, StructuredBase):
                        self.register(obj, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                        continue
                except Exception:
                    pass

                # Callable hook
                if callable(obj):
                    try:
                        # Prefer signature (registry)
                        obj(self)
                        continue
                    except TypeError:
                        # Maybe it returns models
                        try:
                            out = obj()
                        except Exception:
                            continue
                    except Exception:
                        continue

                    try:
                        if isinstance(out, type) and issubclass(out, StructuredBase):
                            self.register(out, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                        elif isinstance(out, (list, tuple, set)):
                            for m in out:
                                if isinstance(m, type) and issubclass(m, StructuredBase):
                                    self.register(m, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                    except Exception:
                        continue
