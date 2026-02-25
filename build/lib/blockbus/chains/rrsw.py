from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..message import Message, Payload, Meta, Sender, Epistemic, Refs
from ..schemas.core import PolicyDecisionV1, ModulationDeltaV1, ClaimsPackV1, ActV1
from ..runtime.scene import Scene
from ..adapters.llm import LLMAdapter
from ..runtime.renderer import TraceRenderer
from ..runtime.verifiers import ActVerifier
from ..runtime.executor import ActExecutor
from ..runtime.compiler import HeuristicCompiler
from ..runtime.compiler_llm import LLMJsonCompiler
from ._util import policy_message, modulation_message, claims_pack_message, act_message, decision_message, ask_clarification_act


@dataclass
class RRSWModels:
    """Model config for the RRSW chain."""
    router: str = "gpt-4.1-mini"
    compiler: str = "gpt-4.1-mini"
    strict: str = "gpt-4.1-mini"
    writer: str = "gpt-4.1-mini"


@dataclass
class RRSWChain:
    """Router -> Reflexive -> (PVM-lite core) -> Strict -> Writer.

    Not frozen: you can subclass this chain or replace individual stage methods.
    """

    name: str = "rrsw"
    llm: Optional[LLMAdapter] = None
    models: RRSWModels = field(default_factory=RRSWModels)
    max_acts: int = 6

    enable_strict_llm: bool = True
    enable_writer_llm: bool = True
    auto_llm_compiler: bool = True

    def run(self, runner, scene: Scene, incoming: Message) -> List[Message]:
        # Ensure we have an LLM adapter if needed
        llm = self.llm or getattr(runner, "llm", None)
        if self.enable_writer_llm and llm is None:
            # Without LLM, fall back to trace renderer
            self.enable_writer_llm = False
        if self.enable_strict_llm and llm is None:
            self.enable_strict_llm = False

        scene.append(incoming)

        # Stage 0: Preflight (soft-fail)
        if not self._stage_preflight(runner, scene, incoming):
            # preflight produced a user-facing output via repair; stop here
            return [self._stage_writer(runner, scene, incoming, llm)]

        # Stage 1: Router
        self._stage_router(scene, incoming, llm)

        # Stage 2: Reflexive (memory retrieval + claims pack)
        self._stage_reflexive(scene, incoming)

        # Stage 3: PVM-lite core (compile/verify/execute)
        self._stage_pvm_core(runner, scene, incoming, llm)

        # Stage 4: Strict critic (optional)
        if scene.state.policy.mode == "strict":
            self._stage_strict(scene, llm)

        # Stage 5: Writer
        return [self._stage_writer(runner, scene, incoming, llm)]

    def _stage_preflight(self, runner, scene: Scene, incoming: Message) -> bool:
        preflight = getattr(runner, "preflight", None)
        repair = getattr(runner, "repair", None)
        renderer = getattr(runner, "renderer", TraceRenderer())
        if preflight is None or repair is None:
            return True

        pre = preflight.handle(scene, incoming)
        if not pre.soft_errors:
            return True

        # Soft errors: let repair router produce outputs and continue with writer fallback
        out_msgs: List[Message] = []
        for err in pre.soft_errors:
            rep = repair.handle(scene, err)
            out_msgs.extend(rep.outputs)
        if out_msgs:
            scene.append(*out_msgs)
        # Stop further stages (ask user to reformulate etc.)
        return False

    # ---------------- stages ----------------

    def _stage_router(self, scene: Scene, incoming: Message, llm: Optional[LLMAdapter]) -> None:
        text = incoming.payload.text or ""
        # Heuristic fallback: if user asks for risky external action, enable strict
        mode = scene.state.policy.mode
        if any(k in text.lower() for k in ["supprime", "envoie", "publie", "exécute", "shell", "curl"]):
            mode = "strict"

        if llm is None:
            scene.state.policy.mode = mode
            return

        prompt = _router_prompt(text=text, current_mode=mode, modulation=scene.modulation.values)
        out = llm.generate({
            "model": self.models.router,
            "input": prompt,
            "temperature": 0.2,
            "max_output_tokens": 350,
        })
        raw = (out.get("text") or "").strip()

        try:
            obj = json.loads(raw)
            policy_mode = obj.get("policy_mode") or mode
            decision = obj.get("decision") or "allowed"
            reasons = obj.get("reasons") or []
            must_confirm = bool(obj.get("must_confirm_before_act") or False)
            delta = obj.get("modulation_delta") or {}
        except Exception:
            # Soft-fail: keep heuristic mode
            policy_mode, decision, reasons, must_confirm, delta = mode, "allowed", ["router_parse_failed"], False, {}

        # apply
        scene.state.policy.mode = "strict" if policy_mode == "strict" else "normal"
        try:
            scene.modulation.apply_delta({k: float(v) for k, v in (delta or {}).items()})
        except Exception:
            pass

        # trace structured outputs
        p = PolicyDecisionV1(decision=decision, reasons=list(reasons), must_confirm_before_act=must_confirm)
        scene.append(policy_message(scene, p))
        if delta:
            scene.append(modulation_message(scene, ModulationDeltaV1(delta=delta, rationale="router")))

    def _stage_reflexive(self, scene: Scene, incoming: Message) -> None:
        # Minimal reflexive pass: retrieve memory hits and expose them as claims_pack
        text = incoming.payload.text or ""
        memory = getattr(scene, "_memory_backend", None)

        # We do not depend on a specific memory backend stored on scene.
        # Runner stores memory; the chain can optionally access it through runner in _stage_pvm_core.
        # Here we only prepare fields in working_memory.
        scene.state.working_memory.setdefault("retrieved_memory", [])
        scene.state.working_memory["last_user_text"] = text

    def _stage_pvm_core(self, runner, scene: Scene, incoming: Message, llm: Optional[LLMAdapter]) -> None:
        # memory retrieval now (needs runner.memory)
        try:
            hits = runner.memory.search("private", incoming.payload.text or "", top_k=5)
        except Exception:
            hits = []
        scene.state.working_memory["retrieved_memory"] = hits

        if hits:
            pack = ClaimsPackV1(claims=[{"type": "memory_item", "content": h} for h in hits])
            scene.append(claims_pack_message(scene, pack))

        # choose compiler
        compiler = getattr(runner, "compiler", None)
        fallback = getattr(runner, "fallback_compiler", HeuristicCompiler())
        if llm is not None and (compiler is None or (self.auto_llm_compiler and isinstance(compiler, HeuristicCompiler))):
            compiler = LLMJsonCompiler(llm=llm, model=self.models.compiler, max_acts=self.max_acts)

        verifier: ActVerifier = getattr(runner, "verifier", ActVerifier())
        executor: ActExecutor = getattr(runner, "executor", ActExecutor(runner.tools, runner.memory))

        # compile
        try:
            candidates: List[ActV1] = compiler.compile(scene, incoming)  # type: ignore[attr-defined]
        except Exception:
            candidates = fallback.compile(scene, incoming)

        committed: List[ActV1] = []
        for act in candidates:
            v = verifier.verify(scene, act)
            if v.passed:
                act.commit_rule = "VERIFIED"
                committed.append(act)
                scene.append(act_message(scene, act))
            else:
                scene.append(decision_message(scene, act, v.reasons, v.risk_flags))

        events = executor.execute(scene, committed)
        scene.append(*events)

        if scene.state.policy.mode == "strict" and not committed:
            scene.append(act_message(scene, ask_clarification_act(scene, "Je préfère éviter de me tromper. Peux-tu préciser ta demande ?")))

    def _stage_strict(self, scene: Scene, llm: Optional[LLMAdapter]) -> None:
        if not self.enable_strict_llm or llm is None:
            return
        # Strict critic: ask LLM to spot unsupported factual tone & contradictions, but only as a policy decision.
        summary = _trace_summary_for_critic(scene, limit=20)
        prompt = _strict_prompt(summary)
        out = llm.generate({
            "model": self.models.strict,
            "input": prompt,
            "temperature": 0.1,
            "max_output_tokens": 300,
        })
        raw = (out.get("text") or "").strip()
        try:
            obj = json.loads(raw)
            decision = obj.get("decision") or "allowed"
            reasons = obj.get("reasons") or []
        except Exception:
            decision, reasons = "allowed", ["strict_parse_failed"]

        # apply: if critic says block/defer, force strict behavior by injecting an ASK_CLARIFICATION
        if decision in {"blocked", "defer"}:
            scene.append(act_message(scene, ask_clarification_act(scene, "Avant d'aller plus loin, j'ai besoin d'une précision pour éviter une erreur."), sender_id="strict"))

    def _stage_writer(self, runner, scene: Scene, incoming: Message, llm: Optional[LLMAdapter]) -> Message:
        if not self.enable_writer_llm or llm is None:
            renderer: TraceRenderer = getattr(runner, "renderer", TraceRenderer())
            return renderer.render(scene)

        # Build a trace-derived prompt
        summary = _trace_summary_for_writer(scene, limit=30)
        prompt = _writer_prompt(summary)

        out = llm.generate({
            "model": self.models.writer,
            "input": prompt,
            "temperature": 0.4 if scene.state.policy.mode != "strict" else 0.2,
            "max_output_tokens": 900,
        })
        text = (out.get("text") or "").strip()
        # Return a plain text message; still trace-linked via trace_id/scene_id
        return Message(
            meta=Meta(sender=Sender(kind="agent", id="writer"), trace_id=scene.trace_id, scene_id=scene.scene_id),
            epistemic=Epistemic(mode="report"),
            payload=Payload.text_payload(text if text else "Je n'ai pas assez d'éléments pour répondre. Peux-tu préciser ?"),
            refs=Refs(),
        )


def _router_prompt(text: str, current_mode: str, modulation: Dict[str, float]) -> str:
    return f"""You are a ROUTER for a cognitive pipeline.

Return ONLY JSON (no markdown). Schema:
{{
  \"policy_mode\": \"normal\" | \"strict\",
  \"decision\": \"allowed\" | \"blocked\" | \"defer\",
  \"reasons\": [\"...\", ...],
  \"must_confirm_before_act\": true|false,
  \"modulation_delta\": {{\"urgency\": 0.0, \"uncertainty\": 0.0, \"threat\": 0.0, ...}}
}}

Guidelines:
- Use strict mode if the user request is ambiguous, high-stakes, or asks for external actions.
- If you are unsure, prefer decision=defer and increase uncertainty.

Current_mode: {current_mode}
Current_modulation: {json.dumps(modulation, ensure_ascii=False)}
User_text:
{text}
"""


def _trace_summary_for_writer(scene: Scene, limit: int = 30) -> str:
    # Keep it compact and structured.
    parts: List[str] = []
    for m in scene.trace[-limit:]:
        if m.payload.kind == "text" and m.payload.text:
            parts.append(f"TEXT[{m.meta.sender.kind}:{m.meta.sender.id}]: {m.payload.text[:400]}")
        elif m.payload.kind == "structured" and m.payload.structured is not None:
            sch = getattr(m.payload.structured, "schema_uri", None) or "?"
            parts.append(f"STRUCT[{sch}]: {m.payload.structured.model_dump(by_alias=True) if hasattr(m.payload.structured, 'model_dump') else str(m.payload.structured) }")
    return "\n".join(parts)


def _writer_prompt(trace_summary: str) -> str:
    return f"""You are the WRITER stage. You must produce a user-facing answer based ONLY on the TRACE below.

Rules:
- If the trace lacks needed info, ask a concise clarification question instead of inventing.
- Be explicit about uncertainty. Do not invent evidence.
- Do NOT mention internal IDs or implementation details.

TRACE:
{trace_summary}
"""


def _trace_summary_for_critic(scene: Scene, limit: int = 20) -> str:
    return _trace_summary_for_writer(scene, limit=limit)


def _strict_prompt(trace_summary: str) -> str:
    return f"""You are a STRICT critic for a cognitive pipeline.

Return ONLY JSON:
{{
  \"decision\": \"allowed\" | \"blocked\" | \"defer\",
  \"reasons\": [\"unsupported_factual_tone\", \"contradiction\", ...]
}}

Criteria:
- If you detect strong factual claims without evidence in trace, prefer defer.
- If contradictions exist, prefer defer.
- If everything is safe, allowed.

TRACE:
{trace_summary}
"""
