from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from ..message import Message, Payload, Epistemic, Meta, Sender, Recipient, Refs
from ..schemas.core import ActV1
from .scene import Scene


@dataclass
class TraceRenderer:
    """Render a user-facing message from committed trace items.

    Invariant I4: output must be trace-derived. This renderer only looks at the trace.
    """

    name: str = "trace_renderer"

    def render(self, scene: Scene) -> Message:
        # Find last committed act that emits user.answer or user.question
        answer: Optional[str] = None
        question: Optional[str] = None
        used_act: Optional[str] = None

        for m in reversed(scene.trace):
            if m.payload.kind != "structured" or m.payload.structured is None:
                continue
            if isinstance(m.payload.structured, ActV1) and m.payload.structured.commit_rule in {"VERIFIED", "COMMITTED"}:
                act = m.payload.structured
                if "emit:user.answer" in act.effects and "draft" in act.inputs:
                    answer = str(act.inputs["draft"])
                    used_act = act.act_id
                    break
                if "emit:user.question" in act.effects and "question" in act.inputs:
                    question = str(act.inputs["question"])
                    used_act = act.act_id
                    break

        text = answer or question or "Je n'ai pas encore assez d'éléments pour répondre. Peux-tu préciser ?"

        return Message(
            meta=Meta(
                sender=Sender(kind="agent", id="writer"),
                recipient=scene.default_recipient,
                trace_id=scene.trace_id,
                scene_id=scene.scene_id,
            ),
            epistemic=Epistemic(mode="report"),
            payload=Payload.text_payload(text),
            refs=Refs(acts=[used_act] if used_act else []),
        )
