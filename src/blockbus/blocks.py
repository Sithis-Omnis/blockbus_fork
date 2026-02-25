from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
from .circuit.template import render_template
from .utils import dotted_set, dotted_get
import json

BlockFn = Callable[[Dict[str, Any], Any], None]

def normalize_input() -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        text = env.get("input_text","")
        env.setdefault("input", {})
        env["input"]["text"] = str(text)
        # type inference
        try:
            env["input"]["json"] = json.loads(env["input"]["text"])
            env["input"]["type"] = "json"
        except Exception:
            env["input"]["json"] = None
            env["input"]["type"] = "text"
        env["input"]["value"] = env["input"]["json"] if env["input"]["type"]=="json" else env["input"]["text"]
    return _b

def memory_search(scope: str="private:chat", k: int=6) -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        q = env.get("input",{}).get("text","")
        items = ctx.memory.search(scope, q, k)
        env.setdefault("memory", {})
        env["memory"]["items"] = items
        env["memory"]["context"] = "\n".join([it.get("text") or "" for it in items if it.get("text")])
    return _b

def memory_add(scope: str="private:chat", text_path: str="output.text") -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        t = dotted_get(env, text_path, None)
        if t:
            ctx.memory.add(scope, text=str(t))
    return _b

def llm_prompt(template: str, *, max_tokens: int=512, temperature: float=0.2) -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        prompt = render_template(template, env)
        res = ctx.llm.complete(prompt, max_tokens=max_tokens, temperature=temperature)
        env.setdefault("llm", {})
        env["llm"]["prompt"] = prompt
        env["llm"]["text"] = res.get("text","")
        env.setdefault("output", {})
        env["output"]["text"] = env["llm"]["text"]
    return _b

def output_text() -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        # no-op: output.text is expected
        pass
    return _b
