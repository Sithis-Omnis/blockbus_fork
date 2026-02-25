from __future__ import annotations

"""UI metadata registry (optional).

Contracts
---------
Entry points group: ``blockbus.ui``

Each entry point may be:
- a ``BlockUIMeta`` instance
- a callable that accepts ``registry`` and registers items
- a callable that returns an iterable of ``BlockUIMeta``

Failures are swallowed: UI must never break the runtime.

v28-D1 adds provenance metadata (dist/group/entrypoint) for UI items.
This is informational only.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Dict, Optional, Iterator

from .spec import BlockUIMeta
from ..utils import entrypoint_is_allowed, entrypoint_dist_name
from ..packs.provenance import OriginRef


@dataclass
class UIProviderError:
    provider: str
    error: str


class UIRegistry:
    def __init__(self) -> None:
        self._items: Dict[str, BlockUIMeta] = {}
        self._origins: Dict[str, OriginRef] = {}
        self._origin_stack: list[OriginRef] = []
        self._loaded = False
        self.provider_errors: list[UIProviderError] = []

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

    def register(
        self,
        meta: BlockUIMeta,
        *,
        origin_dist: Optional[str] = None,
        origin_group: Optional[str] = None,
        origin_ep_name: Optional[str] = None,
    ) -> None:
        op = str(meta.op)
        self._items[op] = meta
        cur = self._current_origin()
        dist = str(origin_dist if origin_dist is not None else cur.dist)
        group = str(origin_group if origin_group is not None else cur.group)
        epn = str(origin_ep_name if origin_ep_name is not None else cur.ep_name)
        self._origins[op] = OriginRef(dist=dist, group=group, ep_name=epn)

    def origin_for(self, op: str) -> OriginRef:
        return self._origins.get(str(op), OriginRef(dist="", group="", ep_name=""))

    def get(self, op: str) -> Optional[BlockUIMeta]:
        return self._items.get(str(op))

    def list(self) -> Dict[str, BlockUIMeta]:
        return dict(self._items)

    def ensure_loaded(self, *, allow: Optional[list[str]] = None) -> None:
        if self._loaded:
            return
        self._loaded = True

        # Builtins are optional and safe.
        try:
            from .builtin import BUILTIN_UI

            for m in BUILTIN_UI:
                self.register(m, origin_dist="blockbus", origin_group="builtin", origin_ep_name="")
        except Exception:
            pass

        self._load_entrypoints(allow=allow)

    def _load_entrypoints(self, group: str = "blockbus.ui", *, allow: Optional[list[str]] = None) -> None:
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
                except Exception as e:
                    self.provider_errors.append(UIProviderError(provider=str(ep), error=str(e)))
                    continue

                try:
                    if isinstance(obj, BlockUIMeta):
                        self.register(obj, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                        continue
                except Exception:
                    pass

                if callable(obj):
                    # First try "registry" signature
                    try:
                        obj(self)
                        continue
                    except TypeError:
                        pass
                    except Exception as e:
                        self.provider_errors.append(UIProviderError(provider=str(ep), error=str(e)))
                        continue

                    # Maybe it returns items
                    try:
                        out = obj()
                    except Exception as e:
                        self.provider_errors.append(UIProviderError(provider=str(ep), error=str(e)))
                        continue

                    try:
                        if isinstance(out, BlockUIMeta):
                            self.register(out, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                        elif isinstance(out, (list, tuple, set)):
                            for it in out:
                                if isinstance(it, BlockUIMeta):
                                    self.register(it, origin_dist=dist, origin_group=group, origin_ep_name=epn)
                    except Exception as e:
                        self.provider_errors.append(UIProviderError(provider=str(ep), error=str(e)))
