from __future__ import annotations
import re
from typing import Any, Dict
from ..utils import dotted_get

_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_\.]+)\s*\}\}")

def render_template(s: str, env: Dict[str, Any]) -> str:
    def repl(m):
        path = m.group(1)
        val = dotted_get(env, path, "")
        return "" if val is None else str(val)
    return _PATTERN.sub(repl, s)

def resolve_value(v: Any, env: Dict[str, Any]) -> Any:
    # "$path" => env lookup
    if isinstance(v, str) and v.startswith("$") and len(v) > 1:
        return dotted_get(env, v[1:], None)
    # template substitution
    if isinstance(v, str) and "{{" in v and "}}" in v:
        return render_template(v, env)
    return v
