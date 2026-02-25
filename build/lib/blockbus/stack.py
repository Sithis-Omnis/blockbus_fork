from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional
from .project import Project
from .adapters.llm import LLMAdapter

BlockFn = Callable[[Dict[str, Any], Any], None]

class Stack:
    """Python-side composition API (mirrors Circuit DSL)."""
    def __init__(self, *, llm=None, memory=None, tools=None):
        self.blocks: List[BlockFn] = []
        self.llm = llm
        self.memory = memory
        self.tools = tools

    def then(self, block: BlockFn) -> "Stack":
        self.blocks.append(block)
        return self

    def run(self, ctx, *, input_text: str, env: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        env = dict(env or {})
        env["input_text"] = input_text
        for b in self.blocks:
            b(env, ctx)
        return env

    def run_text(self, input_text: str, *, ctx=None) -> str:
        if ctx is None:
            # minimal ad-hoc context
            class _Ctx: pass
            c = _Ctx()
            c.llm = self.llm
            c.memory = self.memory
            c.tools = self.tools
            ctx = c
        env = self.run(ctx, input_text=input_text)
        return str(((env.get("output") or {}).get("text")) or "")
