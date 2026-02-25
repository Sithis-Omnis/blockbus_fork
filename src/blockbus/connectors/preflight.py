from __future__ import annotations

from dataclasses import dataclass

from pydantic import ValidationError

from .base import ConnectorResult, ConnectorMeta
from ..message import Message, Payload, Epistemic, Meta, Sender
from ..schemas.core import ErrorReportV1
from ..ports import PortSpec


@dataclass
class PreflightValidator:
    """Soft preflight: validate Message M shape and registered schema.

    In soft mode, we do NOT raise: we return an error.report/v1 message.
    """

    registry: "SchemaRegistry"  # noqa: F821
    name: str = "preflight"
    in_port: PortSpec = PortSpec(name="preflight.in", accepts_kinds={"text", "structured", "control", "error"})

    strict: bool = False

    def handle(self, scene: "Scene", m: Message) -> ConnectorResult:  # noqa: F821
        meta = ConnectorMeta(name=self.name)
        res = ConnectorResult(meta=meta)

        try:
            _ = Message.model_validate(m.model_dump())
        except ValidationError as e:
            res.soft_errors.append(_make_error(scene, "invalid_message", str(e)))
            return res

        if m.payload.kind == "structured" and m.payload.structured is not None:
            schema_uri = m.payload.structured.schema_uri
            if not self.registry.knows(schema_uri):
                res.soft_errors.append(_make_error(scene, "unknown_schema", f"Unknown schema: {schema_uri}"))
                return res

        res.outputs.append(m)
        return res


def _make_error(scene: "Scene", code: str, msg: str) -> Message:  # noqa: F821
    return Message(
        meta=Meta(sender=Sender(kind="system", id="blockbus"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="error"),
        payload=Payload.structured_payload(ErrorReportV1(error_code=code, message=msg, retryable=False)),
    )
