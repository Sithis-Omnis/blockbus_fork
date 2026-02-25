from pydantic import Field

from blockbus.message import Message, Payload, Meta, Sender
from blockbus.schemas.core import StructuredBase


class MySchemaV1(StructuredBase):
    schema_uri: str = Field("my.schema/v1", alias="schema")
    x: int


def test_payload_structured_accepts_plugin_model():
    m = Message(
        meta=Meta(sender=Sender(kind="system", id="t")),
        payload=Payload.structured_payload(MySchemaV1(x=3)),
    )
    assert m.payload.kind == "structured"
    assert m.payload.structured is not None
    assert m.payload.structured.schema_uri == "my.schema/v1"

    wire = m.to_wire()
    m2 = Message.from_wire(wire)
    assert m2.payload.kind == "structured"
    # From wire, plugin schema is not known to core → preserved as StructuredUnknown (graftable)
    assert m2.payload.structured is not None
    assert m2.payload.structured.schema_uri == "my.schema/v1"
