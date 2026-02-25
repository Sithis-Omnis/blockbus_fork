from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .base import ConnectorResult, ConnectorMeta
from ..message import Message, Payload, Epistemic, Meta, Sender
from ..schemas.core import ErrorReportV1
from ..ports import PortSpec


@dataclass
class RepairRouter:
    """Turn soft errors into repair actions.

    Default behavior:
    - emit the error report (for trace)
    - emit a clarification question to the user
    """

    name: str = "repair"
    in_port: PortSpec = PortSpec(name="repair.in", accepts_kinds={"structured", "error"})

    def handle(self, scene: "Scene", m: Message) -> ConnectorResult:  # noqa: F821
        meta = ConnectorMeta(name=self.name)
        res = ConnectorResult(meta=meta)

        res.outputs.append(m)  # keep error in trace

        question = _clarify_from_error(m)
        if question:
            res.outputs.append(Message(
                meta=Meta(
                    sender=Sender(kind="system", id="blockbus"),
                    recipient=scene.default_recipient,
                    trace_id=scene.trace_id,
                    scene_id=scene.scene_id,
                ),
                epistemic=Epistemic(mode="question"),
                payload=Payload.text_payload(question),
            ))
        return res


def _clarify_from_error(m: Message) -> Optional[str]:
    if m.payload.kind == "structured" and isinstance(m.payload.structured, ErrorReportV1):
        if m.payload.structured.error_code == "unknown_schema":
            return "Je ne reconnais pas le type de message reçu. Peux-tu préciser le schéma attendu ou fournir un exemple valide ?"
        if m.payload.structured.error_code == "invalid_message":
            return "Le message reçu n'est pas valide (format). Peux-tu reformuler ou fournir un objet JSON/YAML conforme au schéma ?"
    return "Je n'arrive pas à traiter ce message. Peux-tu reformuler plus simplement ?"
