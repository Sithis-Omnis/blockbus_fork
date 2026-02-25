import os
from blockbus.message import Message, Meta, Sender, Payload
from blockbus.runtime.scene import Scene
from blockbus.runtime.runner import Runner
from blockbus.runtime.compiler_llm import LLMJsonCompiler
from blockbus.adapters import OpenAIAdapter
from blockbus.chains.rrsw import RRSWChain, RRSWModels

def main():
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY in your environment.")

    scene = Scene()
    runner = Runner()

    # OpenAI backend (shared by chain stages)
    llm = OpenAIAdapter(model="gpt-4.1-mini")
    runner.llm = llm

    # Use an 'enchainement' (chain): Router -> Reflexive -> Strict -> Writer
    runner.chain = RRSWChain(
        llm=llm,
        models=RRSWModels(
            router="gpt-4.1-mini",
            compiler="gpt-4.1-mini",
            strict="gpt-4.1-mini",
            writer="gpt-4.1-mini",
        ),
        enable_strict_llm=True,
        enable_writer_llm=True,
    )

    # Optionally: LLM compiler for ACTs (you can remove this line to use heuristic compiler)
    runner.compiler = LLMJsonCompiler(llm=llm, model="gpt-4.1-mini", max_acts=6)

    incoming = Message(
        meta=Meta(sender=Sender(kind="user", id="quentin"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        payload=Payload.text_payload("Explique-moi le principe 'propose vs commit' du PVM, avec un exemple."),
    )

    out = runner.run_scene(scene, incoming)[0]
    print(out.payload.text)

if __name__ == "__main__":
    main()
