from __future__ import annotations
import ast
from dataclasses import dataclass
from typing import Any, Dict
from ..utils import dotted_get

class EnvProxy:
    def __init__(self, env: Dict[str, Any], prefix: str):
        self._env = env
        self._prefix = prefix

    def __getattr__(self, item: str):
        path = f"{self._prefix}.{item}" if self._prefix else item
        val = dotted_get(self._env, path, None)
        if isinstance(val, dict):
            return EnvProxy(self._env, path)
        return val

def safe_eval(expr: str, env: Dict[str, Any]) -> bool:
    """Evaluate a boolean expression safely.

    Allowed:
    - literals, comparisons, boolean ops, unary not
    - attribute access on root proxies: input/output/memory/vars/llm
    Disallowed:
    - function calls, subscripting, comprehensions, etc.
    """
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Call, ast.Subscript, ast.Lambda, ast.ListComp, ast.DictComp, ast.GeneratorExp, ast.Await)):
            raise ValueError("Unsafe expression: calls/subscripts not allowed")
        if isinstance(node, ast.Name):
            if node.id not in {"input","output","memory","vars","llm","True","False","None"}:
                # allow bare names only for booleans/None and root proxies
                raise ValueError(f"Unknown name in expr: {node.id}")
    scope = {
        "input": EnvProxy(env, "input"),
        "output": EnvProxy(env, "output"),
        "memory": EnvProxy(env, "memory"),
        "vars": EnvProxy(env, "vars"),
        "llm": EnvProxy(env, "llm"),
        "True": True,
        "False": False,
        "None": None,
    }
    return bool(eval(compile(tree, "<expr>", "eval"), {"__builtins__": {}}, scope))
