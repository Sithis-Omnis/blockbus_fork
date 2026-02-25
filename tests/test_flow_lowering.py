from blockbus.project import Project
from blockbus.circuit.loader import CircuitSpec
from blockbus.circuit.runner import run_circuit
from blockbus.utils import dotted_get


def test_repeat_lowered(tmp_path):
    p = Project.init(tmp_path, provider="none")

    def bump(_params, env, _ctx):
        cur = dotted_get(env, "vars.counter", 0) or 0
        env.setdefault("vars", {})
        return {"set": {"vars.counter": int(cur) + 1}}

    def export(_params, env, _ctx):
        return {"counter": dotted_get(env, "vars.counter", 0) or 0}

    p.ops.register("test.bump", bump, infer=False)
    p.ops.register("test.export", export, infer=False)

    spec = CircuitSpec(
        version=1,
        steps=[
            {"input.normalize": {}},
            {"flow.repeat": {"times": 3, "do": [{"test.bump": {}}]}},
            {"test.export": {"out": {"counter": "output.text"}}},
            {"output.text": {}},
        ],
    )
    out = run_circuit(p, spec, input_text="x")
    assert out == "3"


def test_foreach_lowered(tmp_path):
    p = Project.init(tmp_path, provider="none")

    def add(_params, env, _ctx):
        s = dotted_get(env, "vars.sum", 0) or 0
        x = dotted_get(env, "vars.x", 0) or 0
        return {"set": {"vars.sum": int(s) + int(x)}}

    def export(_params, env, _ctx):
        return {"sum": dotted_get(env, "vars.sum", 0) or 0}

    p.ops.register("test.add", add, infer=False)
    p.ops.register("test.export", export, infer=False)

    spec = CircuitSpec(
        version=1,
        steps=[
            {"input.normalize": {}},
            {"flow.foreach": {"over": [1, 2, 3], "as": "x", "do": [{"test.add": {}}]}},
            {"test.export": {"out": {"sum": "output.text"}}},
            {"output.text": {}},
        ],
    )
    out = run_circuit(p, spec, input_text="x")
    assert out == "6"


def test_while_lowered(tmp_path):
    p = Project.init(tmp_path, provider="none")

    def init(_params, _env, _ctx):
        return {"set": {"vars.counter": 0}}

    def bump(_params, env, _ctx):
        cur = dotted_get(env, "vars.counter", 0) or 0
        return {"set": {"vars.counter": int(cur) + 1}}

    def export(_params, env, _ctx):
        return {"counter": dotted_get(env, "vars.counter", 0) or 0}

    p.ops.register("test.bump", bump, infer=False)
    p.ops.register("test.export", export, infer=False)
    p.ops.register("test.init", init, infer=False)

    spec = CircuitSpec(
        version=1,
        steps=[
            {"input.normalize": {}},
            {"test.init": {}},
            {"flow.while": {"cond": "vars.counter < 3", "max_iter": 10, "do": [{"test.bump": {}}]}},
            {"test.export": {"out": {"counter": "output.text"}}},
            {"output.text": {}},
        ],
    )
    out = run_circuit(p, spec, input_text="x")
    assert out == "3"
