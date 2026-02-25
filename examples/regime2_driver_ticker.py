from __future__ import annotations

from blockbus import Project, Builder
from blockbus.core.kernel import RuntimeKernel
from blockbus.circuit.expr import safe_eval
from blockbus.circuit.runtime_execute import exec_ir_node
from blockbus.drivers import TickerDriver


def main():
    p = Project.init("./.tmp_blockbus", provider="none")

    p.tools.register("demo.ping", lambda x=1: {"pong": x})

    B = Builder(name="ticker_demo")
    ping = B.op("tools.call", name="demo.ping", args={"x": 1}, out={"result": "vars.last"})
    G = B.build()

    kernel = RuntimeKernel(eval_edge=lambda c, e: bool(safe_eval(c, e)))
    driver = TickerDriver(every_seconds=1.0, max_ticks=3)

    driver.run(
        kernel=kernel,
        graph=G,
        env_factory=lambda: {"vars": {}, "memory": {}, "llm": {}, "output": {}, "trace": []},
        ctx=p,
        execute_node=exec_ir_node,
    )


if __name__ == "__main__":
    main()
