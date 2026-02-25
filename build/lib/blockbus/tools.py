from __future__ import annotations

"""Tools integration.

Why tools are NOT ops
---------------------
In BlockBus, an **op** is a node executable by the kernel. A **tool** is an
external capability that may come from *any* project (LangChain tools,
home-grown OSINT scripts, HTTP APIs, etc.).

The kernel does not need to know about tools. A generic op such as
`tools.call` bridges to a tools hub.

This module is intentionally dependency-light and best-effort:
- If no tool providers are installed, the system still works.
- Tool providers are optional plugins loaded via entry points.

v28-D1 adds provenance metadata (dist/group/entrypoint) for tools.
This is informational only; semantics are unchanged.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Optional, Protocol, Iterator

from .utils import entrypoint_is_allowed, entrypoint_dist_name
from .packs.provenance import OriginRef


class ToolProvider(Protocol):
    """Optional plugin interface.

    A provider can expose many tools (e.g. a LangChain toolset), and must be
    callable by name.
    """

    name: str

    def list_tools(self) -> Iterable[str]:
        ...

    def call_tool(self, tool_name: str, args: Dict[str, Any]) -> Any:
        ...

    # Optional (v21): ToolSpec discovery for no-code UI.
    # Providers may implement either method.
    def list_tool_specs(self) -> Dict[str, Dict[str, Any]]:  # pragma: no cover
        ...

    def get_tool_spec(self, tool_name: str) -> Dict[str, Any]:  # pragma: no cover
        ...


def _accepts_kwargs(fn: Callable[..., Any]) -> bool:
    import inspect

    sig = inspect.signature(fn)
    for p in sig.parameters.values():
        if p.kind == p.VAR_KEYWORD:
            return True
    # If all required params are present we can still do kwargs, but keep simple.
    return True


@dataclass
class ToolInfo:
    name: str
    provider: str


class ToolHub:
    """Dispatch to local functions and optional providers."""

    def __init__(self):
        self._local: Dict[str, Callable[..., Any]] = {}
        self._specs: Dict[str, Dict[str, Any]] = {}
        self._providers: List[ToolProvider] = []
        self._loaded_eps = False

        # v28-D1 provenance
        self._origins: Dict[str, OriginRef] = {}
        self._origin_stack: list[OriginRef] = []
        self._provider_origin_by_id: Dict[int, OriginRef] = {}
        self._provider_origin_by_name: Dict[str, OriginRef] = {}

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

    def _provider_origin(self, provider: ToolProvider) -> OriginRef:
        # Prefer explicit attachment by id.
        o = self._provider_origin_by_id.get(id(provider))
        if o is not None:
            return o
        # Fallback by provider.name.
        try:
            nm = str(getattr(provider, "name", "") or "")
            if nm and nm in self._provider_origin_by_name:
                return self._provider_origin_by_name[nm]
        except Exception:
            pass
        return OriginRef(dist="", group="", ep_name="")

    # ------------------------- local tools API -------------------------

    def register(
        self,
        name: str,
        fn: Callable[..., Any],
        *,
        spec: Optional[Dict[str, Any]] = None,
        origin_dist: Optional[str] = None,
        origin_group: Optional[str] = None,
        origin_ep_name: Optional[str] = None,
    ) -> None:
        """Register a local tool.

        Parameters
        ----------
        name:
            Tool name used by `tools.call`.
        fn:
            Callable invoked with kwargs.
        spec:
            Optional ToolSpec payload (structured, schema=tool.spec/v1).
            Stored best-effort for UI discovery.
        """
        tname = str(name)
        self._local[tname] = fn
        if isinstance(spec, dict):
            self._specs[tname] = spec

        cur = self._current_origin()
        dist = str(origin_dist if origin_dist is not None else cur.dist)
        group = str(origin_group if origin_group is not None else cur.group)
        epn = str(origin_ep_name if origin_ep_name is not None else cur.ep_name)
        self._origins[tname] = OriginRef(dist=dist, group=group, ep_name=epn)

    def get_spec(self, name: str) -> Optional[Dict[str, Any]]:
        tname = str(name)
        if tname in self._specs:
            return self._specs.get(tname)
        # Best-effort: ask providers if they expose ToolSpecs.
        for p in self._providers:
            try:
                if hasattr(p, "get_tool_spec"):
                    spec = getattr(p, "get_tool_spec")(tname)
                    if isinstance(spec, dict):
                        return spec
                if hasattr(p, "list_tool_specs"):
                    mp = getattr(p, "list_tool_specs")()
                    if isinstance(mp, dict) and tname in mp and isinstance(mp[tname], dict):
                        return mp[tname]
            except Exception:
                continue
        return None

    # ------------------------- providers API --------------------------

    def add_provider(self, provider: ToolProvider, *, origin: Optional[OriginRef] = None) -> None:
        self._providers.append(provider)
        if isinstance(origin, OriginRef):
            self._provider_origin_by_id[id(provider)] = origin
            try:
                nm = str(getattr(provider, "name", "") or "")
                if nm:
                    self._provider_origin_by_name[nm] = origin
            except Exception:
                pass

    def load_entrypoints(self, *, allow: Optional[list[str]] = None) -> None:
        """Load providers via entry points group: `blockbus.tools`.

        Each entry point may return either:
        - a ToolProvider instance
        - a callable returning a ToolProvider
        """
        if self._loaded_eps:
            return
        self._loaded_eps = True
        try:
            from importlib.metadata import entry_points

            eps = entry_points()
            group_eps = eps.select(group="blockbus.tools") if hasattr(eps, "select") else eps.get("blockbus.tools", [])
        except Exception:
            group_eps = []

        for ep in group_eps or []:
            if not entrypoint_is_allowed(ep, allow):
                continue
            dist = entrypoint_dist_name(ep) or ""
            epn = str(getattr(ep, "name", "") or "")
            with self.origin_context(dist=dist, group="blockbus.tools", ep_name=epn):
                try:
                    obj = ep.load()
                    provider = obj() if callable(obj) and not hasattr(obj, "call_tool") else obj
                    if provider is None:
                        continue
                    if hasattr(provider, "call_tool") and hasattr(provider, "list_tools"):
                        self.add_provider(provider, origin=OriginRef(dist=dist, group="blockbus.tools", ep_name=epn))  # type: ignore[arg-type]
                except Exception:
                    continue

    # ------------------------- discovery API --------------------------

    def origin_for(self, tool_name: str) -> OriginRef:
        """Return best-effort origin for a tool name."""
        tname = str(tool_name)
        if tname in self._origins:
            return self._origins[tname]
        # Best-effort: attribute to the first provider that declares it.
        for p in self._providers:
            try:
                if tname in set(map(str, p.list_tools())):
                    o = self._provider_origin(p)
                    if o.dist or o.group or o.ep_name:
                        self._origins[tname] = o
                    return o
            except Exception:
                continue
        return OriginRef(dist="", group="", ep_name="")

    def list(self, *, include_providers: bool = True) -> Dict[str, ToolInfo]:
        """Return a mapping of tool_name -> ToolInfo."""
        out: Dict[str, ToolInfo] = {}
        for name in sorted(self._local.keys()):
            out[name] = ToolInfo(name=name, provider="local")
            # Ensure local origin exists.
            self._origins.setdefault(name, self._current_origin())
        if include_providers:
            for p in self._providers:
                try:
                    prov_name = getattr(p, "name", "provider")
                    prov_origin = self._provider_origin(p)
                    for t in p.list_tools():
                        tn = str(t)
                        if tn not in out:
                            out[tn] = ToolInfo(name=tn, provider=str(prov_name))
                        # Only set if no local override.
                        self._origins.setdefault(tn, prov_origin)
                except Exception:
                    continue
        return out

    def list_specs(self) -> Dict[str, Dict[str, Any]]:
        """Return best-effort ToolSpecs for tools (local + providers)."""
        out = dict(self._specs)
        for p in self._providers:
            try:
                if hasattr(p, "list_tool_specs"):
                    mp = getattr(p, "list_tool_specs")()
                    if isinstance(mp, dict):
                        for k, v in mp.items():
                            if isinstance(v, dict):
                                out.setdefault(str(k), v)
            except Exception:
                continue
        return out

    # ---------------------------- call API ----------------------------

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        """Call a tool by name.

        Resolution order:
        1) local registered functions
        2) providers (first provider that declares the tool)
        """
        tname = str(name)

        if tname in self._local:
            fn = self._local[tname]
            return fn(**args) if _accepts_kwargs(fn) else fn(args)

        for p in self._providers:
            try:
                if tname in set(map(str, p.list_tools())):
                    return p.call_tool(tname, args)
            except Exception:
                continue

        raise KeyError(f"Tool not found: {tname}")


# Backward compatible name used in older code.
ToolRegistry = ToolHub
