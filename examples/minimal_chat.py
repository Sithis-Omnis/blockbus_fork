from blockbus.message import Message, Meta, Sender, Payload
from blockbus.runtime.scene import Scene
from blockbus.runtime.runner import Runner

def main():
    runner = Runner()
    scene = Scene()
    scene.default_recipient = None  # optional

    incoming = Message(
        meta=Meta(sender=Sender(kind="user", id="quentin"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        payload=Payload.text_payload("Salut. Peux-tu me résumer le système ?"),
    )

    out = runner.run_scene(scene, incoming)[0]
    print(out.payload.text)

if __name__ == "__main__":
    main()
