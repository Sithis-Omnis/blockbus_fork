"""Regime 1 example — compile/inspect YAML without execution.

Run:
    python -m examples.regime1_no_kernel_psych_compile
"""

from pathlib import Path
import sys

# Allow running from repo checkout without installing the package.
_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if _SRC.exists() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from blockbus.circuit.loader import load_circuit
from blockbus.circuit.compile import compile_circuit


def main() -> None:
    here = Path(__file__).resolve().parent
    spec = load_circuit(here / "regime1_no_kernel_psych.yaml")
    graph = compile_circuit(spec)

    print(f"graph.name={getattr(graph, 'name', None)}")
    print(f"nodes={len(graph.nodes)} edges={len(graph.edges)}")
    for nid, n in list(graph.nodes.items())[:5]:
        print(f"- {nid}: op={n.op}")


if __name__ == "__main__":
    main()
