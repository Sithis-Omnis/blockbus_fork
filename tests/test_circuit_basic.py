from blockbus.project import Project
from blockbus.circuit.loader import CircuitSpec
from blockbus.circuit.runner import run_circuit

class DummyLLM:
    def complete(self, prompt: str, **kw):
        return {"text": "OK"}

def test_if_flow(tmp_path):
    p = Project.init(tmp_path, provider="none")
    # inject dummy llm
    p.llm = DummyLLM()
    spec = CircuitSpec(version=1, steps=[
        {"input.normalize": {}},
        {"flow.if": {"cond": "input.type == 'text'", "then": [{"llm.prompt": {"template": "Hi {{input.text}}", "out": {"text": "output.text"}}}], "else": []}},
        {"output.text": {}},
    ])
    out = run_circuit(p, spec, input_text="hello")
    assert out == "OK"
