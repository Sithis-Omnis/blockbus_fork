from __future__ import annotations

import copy
import datetime as _dt
import uuid
from typing import Any, Dict


def entrypoint_dist_name(ep: Any) -> str:
    """Best-effort distribution name for an importlib.metadata.EntryPoint."""
    try:
        dist = getattr(ep, "dist", None)
        name = getattr(dist, "name", None)
        return str(name or "").strip()
    except Exception:
        return ""


def entrypoint_is_allowed(ep: Any, allow: Any) -> bool:
    """Allowlist match for entrypoints.

    When allowlist mode is enabled, we accept either:
    - entrypoint name (ep.name) OR
    - distribution name (ep.dist.name)

    This makes allowlists robust even if a pack uses different entrypoint names
    across groups, while still being fail-closed (must match allow).
    """
    if not allow:
        return True
    try:
        allow_set = set(map(str, allow))
    except Exception:
        allow_set = set()
    if not allow_set:
        return True
    ep_name = str(getattr(ep, "name", "") or "").strip()
    dist_name = entrypoint_dist_name(ep)
    return (ep_name in allow_set) or (dist_name and dist_name in allow_set)

def now_iso() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

def new_id() -> str:
    return str(uuid.uuid4())

def deep_copy(x: Any) -> Any:
    """Best-effort deep copy.

    BlockBus env frequently contains non-serializable live handles (project ctx,
    DB connections, clients, locks, etc.). A strict deepcopy will fail on those
    objects (e.g. sqlite3.Connection is not picklable).

    Runtime semantics:
    - dict/list trees should be copied so branches can isolate vars/output
    - unknown objects should be *shared by reference* (safe default)

    This function first attempts a normal deepcopy (fast path), then falls back
    to a conservative structural copy that treats unknown objects as atomic.
    """
    try:
        return copy.deepcopy(x)
    except Exception:
        pass

    memo: Dict[int, Any] = {}

    def _copy(v: Any) -> Any:
        vid = id(v)
        if vid in memo:
            return memo[vid]

        # Atomic / immutable-ish primitives
        if v is None or isinstance(v, (bool, int, float, str, bytes)):
            return v
        if isinstance(v, (_dt.datetime, _dt.date, _dt.time, uuid.UUID)):
            return v

        # Common containers
        if isinstance(v, dict):
            out: Dict[Any, Any] = {}
            memo[vid] = out
            for k, vv in v.items():
                out[_copy(k)] = _copy(vv)
            return out
        if isinstance(v, list):
            out_list: list = []
            memo[vid] = out_list
            out_list.extend(_copy(i) for i in v)
            return out_list
        if isinstance(v, tuple):
            out_t = tuple(_copy(i) for i in v)
            memo[vid] = out_t
            return out_t
        if isinstance(v, set):
            out_s = set(_copy(i) for i in v)
            memo[vid] = out_s
            return out_s

        # Unknown objects: keep reference (shared)
        return v

    return _copy(x)

def dotted_get(d: dict, path: str, default=None):
    cur = d
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur

def dotted_set(d: dict, path: str, value):
    parts = path.split(".")
    cur = d
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value

def ensure_list(x):
    if x is None:
        return []
    if isinstance(x, list):
        return x
    return [x]


def clamp01(x: float) -> float:
    """Clamp x into [0,1]."""
    try:
        xf=float(x)
    except Exception:
        xf=0.0
    if xf < 0.0: return 0.0
    if xf > 1.0: return 1.0
    return xf
