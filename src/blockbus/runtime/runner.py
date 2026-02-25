from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from ..catalog import SchemaRegistry
from ..chains.pvm_lite import PvmLiteChain
from ..chains.base import Chain
from ..message import Message, Payload, Epistemic, Meta, Sender, Refs
from ..schemas.core import ActV1, DecisionV1
from ..utils import new_id
from ..connectors.preflight import PreflightValidator
from ..connectors.repair import RepairRouter
from .scene import Scene
from .verifiers import ActVerifier
from .compiler import HeuristicCompiler
from .executor import ActExecutor
from .renderer import TraceRenderer
from .memory import InMemoryBackend
from ..tools import ToolRegistry


@dataclass
class Runner:
    """PVM-lite runtime: propose -> verify -> commit -> execute -> render."""

    registry: SchemaRegistry = field(default_factory=SchemaRegistry)
    verifier: ActVerifier = field(default_factory=ActVerifier)

    # pluggable components
    compiler: object = None  # must have compile(scene, incoming)->list[ActV1]
    fallback_compiler: HeuristicCompiler = field(default_factory=HeuristicCompiler)

    # optional LLM backend (for chains)
    llm: object = None  # should match adapters.llm.LLMAdapter

    # chain (enchainement)
    chain: Chain = field(default_factory=PvmLiteChain)

    tools: ToolRegistry = field(default_factory=ToolRegistry)
    memory: InMemoryBackend = field(default_factory=InMemoryBackend)
    renderer: TraceRenderer = field(default_factory=TraceRenderer)

    def __post_init__(self) -> None:
        if self.compiler is None:
            self.compiler = self.fallback_compiler
        self.preflight = PreflightValidator(registry=self.registry)
        self.repair = RepairRouter()
        self.executor = ActExecutor(self.tools, self.memory)

    def run_scene(self, scene: Scene, incoming: Message) -> List[Message]:
        """Run one step of the scene through the configured Chain."""
        return self.chain.run(self, scene, incoming)


def _act_message(scene: Scene, act: ActV1) -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id="compiler"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="plan", status="plan"),
        payload=Payload.structured_payload(act),
        refs=Refs(acts=[act.act_id]),
    )


def _decision_message(scene: Scene, act: ActV1, reasons: List[str], flags: List[str]) -> Message:
    d = DecisionV1(decision="reject_act", rationale_refs=[act.act_id], risk_flags=flags)
    return Message(
        meta=Meta(sender=Sender(kind="system", id="verifier"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation"),
        payload=Payload.structured_payload(d),
        refs=Refs(acts=[act.act_id]),
    )
