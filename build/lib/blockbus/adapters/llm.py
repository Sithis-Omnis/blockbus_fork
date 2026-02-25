from __future__ import annotations
from typing import Protocol, Dict, Any, Optional

class LLMAdapter(Protocol):
    def complete(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        ...

    # Optional chat-style API. Adapters may implement it.
    def chat(self, messages: list[dict], *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        ...
