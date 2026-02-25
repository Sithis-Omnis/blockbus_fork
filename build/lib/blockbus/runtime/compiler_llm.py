from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List

from ..adapters.llm import LLMAdapter
from ..message import Message
from ..schemas.core import ActV1
from ..utils import new_id


@dataclass
class LLMJsonCompiler:
    """Compile ACT candidates by asking an LLM to emit JSON.

    This is deliberately strict about format, but used through soft-fail:
    if JSON parsing fails, you can fall back to a heuristic compiler.
    """

    llm: LLMAdapter
    model: str = "gpt-4.1-mini"  # default, override in your app
    max_acts: int = 6

    def compile(self, scene: "Scene", incoming: Message) -> List[ActV1]:  # noqa: F821
        user_text = incoming.payload.text or ""

        context_snippets = []
        wm = getattr(scene.state, "working_memory", {}) or {}
        for item in (wm.get("retrieved_memory") or []):
            try:
                context_snippets.append(str(item)[:500])
            except Exception:
                continue

        prompt = _compiler_prompt(
            user_text=user_text,
            strict=(scene.state.policy.mode == "strict"),
            max_acts=self.max_acts,
            context="\n".join(context_snippets) if context_snippets else None,
        )

        # Call adapter (supports both 'generate' legacy adapters and 'complete' BlockBus adapters)
        if hasattr(self.llm, "generate"):
            out = self.llm.generate({
                "model": self.model,
                "input": prompt,
                "temperature": 0.2 if scene.state.policy.mode == "strict" else 0.6,
                "max_output_tokens": 600,
            })
            text = (out.get("text") or "").strip()
        else:
            out = self.llm.complete(
                prompt,
                model=self.model,
                temperature=0.2 if scene.state.policy.mode == "strict" else 0.6,
                max_tokens=600,
                json_mode=True,
            )
            text = (out.get("text") or "").strip()
        acts = _parse_acts_json(text)
        # Ensure act_id exists
        normalized: List[ActV1] = []
        for a in acts:
            if not a.act_id:
                a.act_id = new_id()
            normalized.append(a)
        return normalized


def _compiler_prompt(user_text: str, strict: bool, max_acts: int, context: str | None = None) -> str:
    ctx = "" if not context else ("\n\nContext (retrieved memory / recent facts):\n" + context)
    return f"""You are a compiler that proposes cognitive ACTs for a runtime.

Return ONLY valid JSON (no markdown). The JSON must be a list of objects.
Each object must conform to:

{{
  "schema": "act/v1",
  "act_id": "<uuid or empty>",
  "op": "<string>",
  "inputs": {{...}},
  "outputs": {{...}},
  "effects": ["emit:user.answer" | "emit:user.question" | "call:<tool_name>" | "write:memory.private" | "write:memory.family"],
  "reads": [],
  "writes": [],
  "commit_rule": "PROPOSED",
  "proof": {{"required": [], "provided": []}}
}}

Rules:
- Keep <= {max_acts} acts.
- For user-facing answers, prefer op="RENDER_ANSWER" with inputs.draft as the actual answer text and effects including "emit:user.answer".
- For questions to the user, use op="ASK_CLARIFICATION" with inputs.question and effects including "emit:user.question".
- If you propose any "call:" or "write:memory.family", include inputs.consent_token = "<REQUIRED>".
- If you propose a claim as FACT, include proof.provided with at least 1 evidence id.
- Prefer ASK_CLARIFICATION if the user's request is ambiguous.
- In strict mode={str(strict)}, avoid external calls unless necessary.

User message:
{user_text}
{ctx}
"""


def _parse_acts_json(text: str) -> List[ActV1]:
    try:
        obj = json.loads(text)
    except Exception as e:
        raise ValueError(f"LLM compiler did not return valid JSON: {e}") from e
    if not isinstance(obj, list):
        raise ValueError("LLM compiler output must be a JSON list.")
    acts: List[ActV1] = []
    for item in obj:
        if not isinstance(item, dict):
            continue
        acts.append(ActV1.model_validate(item))
    return acts
