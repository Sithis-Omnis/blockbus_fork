from __future__ import annotations

from dataclasses import dataclass
from typing import List, Protocol

from ..message import Message
from ..schemas.core import ActV1
from ..utils import new_id


class ActCompiler(Protocol):
    """Produces candidate cognitive acts (ACT) from an incoming message."""

    def compile(self, scene: "Scene", incoming: Message) -> List[ActV1]:  # noqa: F821
        ...


@dataclass
class HeuristicCompiler:
    """A no-LLM compiler: useful for tests and bootstrapping.

    Rules:
    - If message is a question (ends with '?'), propose `ASK_CLARIFICATION`.
    - Else propose `RENDER_ANSWER` with the text echoed back.
    """

    def compile(self, scene: "Scene", incoming: Message) -> List[ActV1]:  # noqa: F821
        text = incoming.payload.text or ""
        if "?" in text.strip()[-2:]:
            return [
                ActV1(
                    act_id=new_id(),
                    op="ASK_CLARIFICATION",
                    inputs={"question": "Peux-tu préciser ce que tu attends exactement ?"},
                    effects=["emit:user.question"],
                )
            ]
        return [
            ActV1(
                act_id=new_id(),
                op="RENDER_ANSWER",
                inputs={"draft": f"Tu as dit : {text}"},
                effects=["emit:user.answer"],
            )
        ]
