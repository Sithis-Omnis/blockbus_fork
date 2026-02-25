from blockbus.project import Project
from blockbus.circuit.loader import CircuitSpec
from blockbus.circuit.runner import run_circuit
from blockbus.utils import dotted_get


def test_parallel_lowered_exports(tmp_path):
    p = Project.init(tmp_path, provider="none")

    def set_val(params, _env, _ctx):
        k = str(params.get("k"))
        v = params.get("v")
        return {"set": {f"vars.{k}": v}}

    def after(_params, env, _ctx):
        # Exports must be applied into the *parent* env at join time.
        a = dotted_get(env, "vars.from_A", None)
        b = dotted_get(env, "vars.from_B", None)
        par = dotted_get(env, "vars.parallel", {})
        ok = isinstance(par, dict) and set(par.keys()) == {"A", "B"}
        return {"text": f"{a}-{b}-{'ok' if ok else 'bad'}"}

    p.ops.register("test.set", set_val, infer=False)
    p.ops.register("test.after", after, infer=False)

    spec = CircuitSpec(
        version=1,
        steps=[
            {"input.normalize": {}},
            {
                "flow.parallel": {
                    "branches": {
                        "A": {
                            "steps": [{"test.set": {"in": {"k": "a", "v": "va"}}}],
                            "export": {"vars.a": "vars.from_A"},
                        },
                        "B": {
                            "steps": [{"test.set": {"in": {"k": "b", "v": "vb"}}}],
                            "export": {"vars.b": "vars.from_B"},
                        },
                    }
                }
            },
            {"test.after": {"out": {"text": "output.text"}}},
            {"output.text": {}},
        ],
    )

    out = run_circuit(p, spec, input_text="x")
    assert out == "va-vb-ok"

