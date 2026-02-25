from __future__ import annotations

import json
from typing import Any, Dict, List

class StubLLM:
    """Very small fake LLM so examples run without API keys.

    It is intentionally dumb: it returns predictable JSON for json_mode calls and
    predictable text for normal calls.

    Replace it by configuring a real provider in blockbus.toml.
    """

    def __init__(self):
        self.calls = 0

    def complete(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        # Fallback path used by llm.prompt (and llm.chat if adapter lacks chat()).
        return self.chat([{"role": "user", "content": prompt}], max_tokens=max_tokens, temperature=temperature, json_mode=json_mode)

    def chat(self, messages: List[Dict[str, str]], *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        self.calls += 1
        user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user = m.get("content", "")
                break

        if json_mode or ("Return JSON" in user) or ("JSON" in user and "{" in user):
            # Heuristic: reviewer schema or reflexive schema
            if "approve" in user and "feedback" in user:
                # first review rejects, second approves
                approve = self.calls >= 2
                out = {"approve": approve, "feedback": "Add edge cases + small tests." if not approve else "Looks good."}
            else:
                out = {
                    "plan": "Think, maybe use a tool if needed, then answer.",
                    "answer": "Stub answer based on the request.",
                    "confidence": 0.42,
                    "needs_tool": True if "tool" in user.lower() else False,
                    "tool_name": "demo.search",
                    "tool_args": {"query": "stub query"},
                    "self_critique": "This is a stub; replace with a real LLM for useful output.",
                }
            return {"text": json.dumps(out, ensure_ascii=False)}

        # Non-JSON: produce a short answer
        return {"text": f"[stub-llm] {user[:200].strip()}"}

def demo_search(query: str) -> Dict[str, Any]:
    # No network. Just a placeholder showing tool wiring.
    return {"query": query, "results": [{"title": "Stub result", "snippet": "Replace demo.search with a real web search tool."}]}

def register(project):
    # Install stub LLM so the example runs with llm.chat/llm.prompt.
    project.llm = StubLLM()
    # Install a tiny demo tool to exercise tools.call.
    project.tools.register("demo.search", demo_search)
