from __future__ import annotations

"""Regime 2 example — psychology (toy) circuit built in pure Python.

This file shows:
- Builder (IR construction)
- Gates: `port_contract` (derived from OpSpec ports)
- Kernel execution via `run_graph`

No external LLM/provider is needed.

Run:
    python -m examples.regime2_psychology_builder
"""

from dataclasses import dataclass
from typing import Any, Dict

# Allow running from repo checkout without installing the package.
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

# Import ops module for side-effect registration via @op
from examples import regime2_psychology_ops  # noqa: F401

from blockbus.dsl.builder import Builder
from blockbus.ops import OperatorRegistry, GLOBAL_OPS
from blockbus.runtime.run import run_graph


@dataclass
class MiniProject:
    """Minimal ctx object compatible with runtime_execute.

    We only need `ops` for this example.
    """

    ops: OperatorRegistry


def build_graph():
    b = Builder(name="psychology-toy")

    # Kernel bookkeeping (loop counter)
    loop_setup = b.op("kernel.loop_setup", max_iter=3)

    ingest = b.op("psy.ingest", **{"in": {"text": "$input.text"}})
    extract = b.op("psy.extract_signals")
    tom = b.op("psy.tom_profile")
    formulate = b.op("psy.formulate")
    critic = b.op("psy.critic")

    # Increment loop_i after critique, then revise
    loop_inc = b.op("kernel.loop_inc")
    revise = b.op("psy.revise")

    finish = b.op("psy.finish")

    # Wiring
    b.entry(loop_setup)
    b.edge(loop_setup, ingest)

    # Use OpSpec ports via port_contract gates
    b.edge(ingest, extract, gate={"type": "port_contract"})
    b.edge(extract, tom, gate={"type": "port_contract"})
    b.edge(tom, formulate, gate={"type": "port_contract"})
    b.edge(formulate, critic, gate={"type": "port_contract"})

    # Critic -> inc (no gate needed; inc doesn't consume messages)
    b.edge(critic, loop_inc)

    # inc -> revise expects reflexive note still available as _bb.last_message
    b.edge(loop_inc, revise, gate={"type": "port_contract", "on_missing": "block"})

    # After revision, either loop back to critic or finish
    b.edge(revise, critic, when="vars.loop_i < 2", gate={"type": "port_contract"})
    b.edge(revise, finish, when="vars.loop_i >= 2", gate={"type": "port_contract"})

    return b.build()


def main() -> None:
    # Build a minimal ctx with registered ops.
    reg = OperatorRegistry()
    for _name, meta in GLOBAL_OPS.list().items():
        reg.register_meta(meta)
    project = MiniProject(ops=reg)

    graph = build_graph()

    vignette = (
        "Depuis quelques semaines je me sens très anxieux et je rumine sans arrêt. "
        "J'évite de voir mes amis et j'ai l'impression que ça sera toujours comme ça."
    )

    # Capture kernel events for debugging/projection.
    events = []
    final_env = run_graph(
        project,
        graph,
        input_text=vignette,
        event_sink=lambda ev: events.append(ev),
    )

    print(final_env.get("output", {}).get("text", "(no output)"))
    print(f"events={len(events)}")


if __name__ == "__main__":
    main()
