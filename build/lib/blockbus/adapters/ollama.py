from __future__ import annotations

import json
from typing import Any, Dict
from urllib import request

from .llm import LLMAdapter


class OllamaAdapter:
    """Adapter for a local Ollama server.

    Uses Ollama's native HTTP API:
      - POST /api/chat
      - POST /api/generate

    Default base_url is the usual Ollama port on localhost.

    Notes
    -----
    - This adapter is intentionally dependency-free (stdlib only).
    - Streaming is not implemented here yet (returns full text).
    """

    def __init__(self, model: str, base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def _post_json(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}

    def complete(
        self,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        # Ollama /api/generate expects prompt
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": float(temperature),
                "num_predict": int(max_tokens),
            },
        }
        if json_mode:
            # Best-effort: steer to JSON in text; Ollama does not have a universal json_mode flag.
            payload["format"] = "json"
        raw = self._post_json("/api/generate", payload)
        text = raw.get("response", "") or ""
        return {"text": text, "raw": raw}

    def chat(
        self,
        messages: list[dict],
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": float(temperature),
                "num_predict": int(max_tokens),
            },
        }
        if json_mode:
            payload["format"] = "json"
        raw = self._post_json("/api/chat", payload)
        msg = raw.get("message") or {}
        text = msg.get("content", "") if isinstance(msg, dict) else ""
        return {"text": text or "", "raw": raw}
