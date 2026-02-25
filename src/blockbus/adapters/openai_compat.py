from __future__ import annotations

from typing import Any, Dict


class OpenAICompatibleAdapter:
    """OpenAI-compatible endpoint adapter (Ollama/LMStudio/vLLM).

    Requires the `openai` package. Many compatible endpoints support `chat.completions`.
    Some also support `responses`.
    """

    def __init__(self, base_url: str, api_key: str = "unused", model: str = "gpt-4.1-mini"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        try:
            from openai import OpenAI  # type: ignore
        except Exception as e:
            raise RuntimeError("OpenAI package not installed. Install with: pip install 'blockbus[openai]'") from e
        self._client = OpenAI(base_url=self.base_url, api_key=api_key)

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
        extra = {}
        if json_mode:
            extra["response_format"] = {"type": "json_object"}

        # Prefer chat.completions (widest compatibility)
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **extra,
            )
            text = resp.choices[0].message.content or ""
            return {"text": text, "raw": resp.model_dump()}
        except Exception:
            # Try Responses (some endpoints support it)
            resp = self._client.responses.create(
                model=self.model,
                input=messages,
                max_output_tokens=max_tokens,
                temperature=temperature,
                response_format={"type": "json_object"} if json_mode else None,
            )
            text = getattr(resp, "output_text", None) or ""
            if not text:
                # fallback parse
                try:
                    for item in resp.output:
                        if item.type == "message":
                            for c in item.content:
                                if c.type in ("output_text", "text"):
                                    text += getattr(c, "text", "")
                except Exception:
                    pass
            return {"text": text, "raw": resp.model_dump()}
