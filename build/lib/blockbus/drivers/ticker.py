from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from ..core.kernel import RuntimeKernel
from ..ir.graph import CognitiveGraph


@dataclass
class TickerDriver:
    """Run a graph periodically.

    This is intentionally tiny: the driver handles *when* to run,
    the graph handles *what* to do.
    """

    every_seconds: float = 60.0
    max_ticks: Optional[int] = None
    sleep_fn: Callable[[float], None] = time.sleep

    def run(
        self,
        *,
        kernel: RuntimeKernel,
        graph: CognitiveGraph,
        env_factory: Callable[[], Dict[str, Any]],
        ctx: Any,
        execute_node: Callable,
        start: Optional[str] = None,
    ) -> None:
        ticks = 0
        while True:
            env = env_factory()
            kernel.run(graph, env=env, ctx=ctx, execute_node=execute_node, start=start)
            ticks += 1
            if self.max_ticks is not None and ticks >= self.max_ticks:
                return
            self.sleep_fn(self.every_seconds)
