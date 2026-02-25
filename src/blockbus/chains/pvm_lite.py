from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ..message import Message
from ..runtime.scene import Scene
from ..runtime.compiler import HeuristicCompiler
from ..runtime.executor import ActExecutor
from ..runtime.renderer import TraceRenderer
from ..runtime.memory import InMemoryBackend
from ..tools import ToolRegistry
from ..connectors.preflight import PreflightValidator
from ..connectors.repair import RepairRouter
from ..runtime.verifiers import ActVerifier
from ._util import act_message, decision_message, ask_clarification_act


@dataclass
class PvmLiteChain:
    """Default chain: preflight -> compile -> verify/commit -> execute -> render."""

    name: str = "pvm_lite"

    def run(self, runner, scene: Scene, incoming: Message) -> List[Message]:
        # Ensure core components exist (Runner supplies them, but this keeps the chain reusable)
        preflight: PreflightValidator = getattr(runner, "preflight", PreflightValidator(registry=runner.registry))
        repair: RepairRouter = getattr(runner, "repair", RepairRouter())
        verifier: ActVerifier = getattr(runner, "verifier", ActVerifier())
        compiler = getattr(runner, "compiler", HeuristicCompiler())
        fallback: HeuristicCompiler = getattr(runner, "fallback_compiler", HeuristicCompiler())
        tools: ToolRegistry = getattr(runner, "tools", ToolRegistry())
        memory: InMemoryBackend = getattr(runner, "memory", InMemoryBackend())
        executor: ActExecutor = getattr(runner, "executor", ActExecutor(tools, memory))
        renderer: TraceRenderer = getattr(runner, "renderer", TraceRenderer())

        # 0) append incoming
        scene.append(incoming)

        # 1) preflight
        pre = preflight.handle(scene, incoming)
        if pre.soft_errors:
            out: List[Message] = []
            for err in pre.soft_errors:
                rep = repair.handle(scene, err)
                out.extend(rep.outputs)
            scene.append(*out)
            return [renderer.render(scene)]

        # 2) compile candidates
        try:
            candidates = compiler.compile(scene, incoming)
        except Exception:
            candidates = fallback.compile(scene, incoming)

        # 3) verify + commit subset
        committed = []
        for act in candidates:
            v = verifier.verify(scene, act)
            if v.passed:
                act.commit_rule = "VERIFIED"
                committed.append(act)
                scene.append(act_message(scene, act))
            else:
                scene.append(decision_message(scene, act, v.reasons, v.risk_flags))

        # 4) execute committed acts
        events = executor.execute(scene, committed)
        scene.append(*events)

        # 5) reflect minimal
        if scene.state.policy.mode == "strict" and not committed:
            scene.append(act_message(scene, ask_clarification_act(scene, "Je préfère éviter de me tromper. Peux-tu préciser ta demande ?")))

        return [renderer.render(scene)]
