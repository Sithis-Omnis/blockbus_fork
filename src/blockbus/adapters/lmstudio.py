from __future__ import annotations

import json
from typing import Any, Dict
from urllib import request


class LMStudioAdapter:
    """Adapter for LM Studio's local OpenAI-compatible server.

    LM Studio typically exposes an OpenAI-compatible API at:
      http://localhost:1234/v1

    This adapter is dependency-free (stdlib only).

    Notes
    -----
    - Streaming is not implemented here yet (returns full text).
    """

    def __init__(self, model: str, base_url: str = "http://localhost:1234/v1", api_key: str = "unused"):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def _endpoint(self) -> str:
        # Accept either .../v1 or bare host
        if self.base_url.endswith("/v1"):
            return f"{self.base_url}/chat/completions"
        return f"{self.base_url}/v1/chat/completions"

    def _post_json(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = self._endpoint()
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        # Some servers ignore api_key; keep header for compatibility.
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = request.Request(url, data=data, headers=headers, method="POST")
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
        return self.chat(
            [{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=json_mode,
        )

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
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        raw = self._post_json(payload)
        text = ""
        try:
            choices = raw.get("choices") or []
            if choices:
                msg = choices[0].get("message") or {}
                text = msg.get("content") or ""
        except Exception:
            text = ""
        return {"text": text, "raw": raw}
