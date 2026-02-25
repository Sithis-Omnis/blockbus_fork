from __future__ import annotations
from typing import Any, Dict
from .llm import LLMAdapter

class OpenAIAdapter:
    """Adapter for OpenAI's API (requires `pip install blockbus[openai]`)."""
    def __init__(self, model: str = "gpt-4.1-mini"):
        self.model = model
        try:
            from openai import OpenAI  # type: ignore
        except Exception as e:
            raise RuntimeError("OpenAI package not installed. Install with: pip install 'blockbus[openai]'") from e
        self._client = OpenAI()

    def complete(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        # Using Responses API if available; fallback to chat.completions if needed.
        try:
            resp = self._client.responses.create(
                model=self.model,
                input=prompt,
                max_output_tokens=max_tokens,
                temperature=temperature,
                response_format={"type":"json_object"} if json_mode else None,
            )
            # Extract text
            text = ""
            for item in resp.output:
                if item.type == "message":
                    for c in item.content:
                        if c.type in ("output_text","text"):
                            text += getattr(c, "text", "")
            return {"text": text, "raw": resp.model_dump()}
        except Exception:
            # Fallback
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role":"user","content":prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = resp.choices[0].message.content or ""
            return {"text": text, "raw": resp.model_dump()}

    def chat(self, messages: list[dict], *, max_tokens: int = 512, temperature: float = 0.2, json_mode: bool = False) -> Dict[str, Any]:
        """Chat-style completion.

        Uses Responses API when available (preferred), otherwise falls back to chat.completions.
        """
        try:
            resp = self._client.responses.create(
                model=self.model,
                input=messages,
                max_output_tokens=max_tokens,
                temperature=temperature,
                response_format={"type":"json_object"} if json_mode else None,
            )
            text = ""
            for item in resp.output:
                if item.type == "message":
                    for c in item.content:
                        if c.type in ("output_text","text"):
                            text += getattr(c, "text", "")
            return {"text": text, "raw": resp.model_dump()}
        except Exception:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = resp.choices[0].message.content or ""
            return {"text": text, "raw": resp.model_dump()}
