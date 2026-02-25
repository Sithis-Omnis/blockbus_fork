from blockbus.message import Message, Meta, Sender, Payload
from blockbus.runtime.scene import Scene
from blockbus.runtime.runner import Runner

def test_minimal_chat():
    runner = Runner()
    scene = Scene()
    incoming = Message(
        meta=Meta(sender=Sender(kind="user", id="u"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        payload=Payload.text_payload("Bonjour ?"),
    )
    out = runner.run_scene(scene, incoming)[0]
    assert out.payload.text is not None
