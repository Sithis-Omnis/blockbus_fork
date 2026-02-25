from __future__ import annotations

"""Regime 2 example — psychology (toy) ops.

This is **not** medical advice.
It's a workflow-shaped example showing:
- custom ops registered via @op
- Message M artifacts with extension schemas (psy.* + cog.*)
- OpSpec ports (in_ports/out_ports) so `gate: port_contract` works

Run together with `examples/regime2_psychology_builder.py`.
"""

from dataclasses import dataclass
from typing import Any, Dict, List

from blockbus.message import Message
from blockbus.ops import op
from blockbus.ops.spec import OpSpec, OpPort
from blockbus.utils import dotted_get, dotted_set


def _emit(env: Dict[str, Any], m: Message) -> None:
    """Append a Message into env['trace'] and remember it for gates."""
    env.setdefault("trace", []).append(m.model_dump(by_alias=True, exclude_none=True))
    env.setdefault("_bb", {})
    if isinstance(env.get("_bb"), dict):
        env["_bb"]["last_message"] = m.model_dump(by_alias=True, exclude_none=True)


# -------------------------
# 1) ingest vignette
# -------------------------

INGEST_SPEC = OpSpec(
    name="psy.ingest",
    summary="Ingest a vignette (free-text) into a structured Message.",
    inferred=False,
    in_ports={},
    out_ports={
        "out": OpPort(
            name="out",
            direction="out",
            schemas=["psy.vignette/v1"],
            summary="Emits the vignette as a structured payload.",
        )
    },
)


@op("psy.ingest", spec=INGEST_SPEC, infer=False)
def psy_ingest(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Ingest user text into `psy.vignette/v1`."""
    text = str(p.get("text") or dotted_get(env, "input.text", ""))
    dotted_set(env, "vars.case.text", text)

    m = Message.structured(
        "psy.vignette/v1",
        {
            "text": text,
            "meta": {"source": "user", "lang": "fr"},
        },
    )
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 2) extract signals
# -------------------------

EXTRACT_SPEC = OpSpec(
    name="psy.extract_signals",
    summary="Toy extraction of emotions/cognitions/behaviors from a vignette.",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["psy.vignette/v1"], summary="Requires a vignette."),
    },
    out_ports={
        "out": OpPort(name="out", direction="out", schemas=["psy.signals/v1"], summary="Emits extracted signals."),
    },
)


@op("psy.extract_signals", spec=EXTRACT_SPEC, infer=False)
def psy_extract_signals(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Extract toy signals and store them into env.vars.case.signals."""
    text = str(dotted_get(env, "vars.case.text", ""))

    # Extremely simple heuristics (toy).
    emotions = []
    for w in ("anxieux", "angoissé", "triste", "vide", "colère", "honte", "peur"):
        if w in text.lower():
            emotions.append(w)

    cognitions = []
    for w in ("toujours", "jamais", "nul", "incapable", "catastrophe", "inutile"):
        if w in text.lower():
            cognitions.append(w)

    behaviors = []
    for w in ("évite", "isole", "bois", "dors", "rumine", "fuis"):
        if w in text.lower():
            behaviors.append(w)

    signals = {
        "emotions": emotions,
        "cognitions": cognitions,
        "behaviors": behaviors,
        "summary": "toy extraction",
    }
    dotted_set(env, "vars.case.signals", signals)

    m = Message.structured("psy.signals/v1", signals)
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 3) ToM profile (hypotheses)
# -------------------------

TOM_SPEC = OpSpec(
    name="psy.tom_profile",
    summary="Toy ToM: hypothesize internal states from extracted signals.",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["psy.signals/v1"], summary="Requires extracted signals."),
    },
    out_ports={
        "out": OpPort(name="out", direction="out", schemas=["cog.tom_profile/v1"], summary="Emits a ToM profile."),
    },
)


@op("psy.tom_profile", spec=TOM_SPEC, infer=False)
def psy_tom_profile(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Produce a small `cog.tom_profile/v1` payload."""
    signals = dotted_get(env, "vars.case.signals", {}) or {}
    emotions = signals.get("emotions") or []
    cognitions = signals.get("cognitions") or []

    hypotheses: List[Dict[str, Any]] = []
    if emotions:
        hypotheses.append({"h": "affect_negative", "evidence": emotions, "confidence": 0.6})
    if any(w in ("toujours", "jamais") for w in cognitions):
        hypotheses.append({"h": "thinking_style_all_or_nothing", "evidence": cognitions, "confidence": 0.5})

    payload = {
        "target": "patient",
        "hypotheses": hypotheses,
        "confidence": 0.4 + 0.1 * len(hypotheses),
        "evidence": ["signals"],
        "uncertainties": ["missing context", "no timeline"],
    }
    dotted_set(env, "vars.case.tom", payload)

    m = Message.structured("cog.tom_profile/v1", payload)
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 4) Formulation
# -------------------------

FORMULATE_SPEC = OpSpec(
    name="psy.formulate",
    summary="Toy case formulation from signals + ToM hypotheses.",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["cog.tom_profile/v1"], summary="Requires a ToM profile."),
    },
    out_ports={
        "out": OpPort(name="out", direction="out", schemas=["psy.formulation/v1"], summary="Emits a toy formulation."),
    },
)


@op("psy.formulate", spec=FORMULATE_SPEC, infer=False)
def psy_formulate(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Build a toy formulation. Stores it in env.vars.case.formulation."""
    signals = dotted_get(env, "vars.case.signals", {}) or {}
    tom = dotted_get(env, "vars.case.tom", {}) or {}

    formulation = {
        "presenting_problem": "free-text vignette",
        "maintaining_factors": [
            "avoidance" if (signals.get("behaviors") or []) else "unknown",
            "rumination" if "rumine" in (signals.get("behaviors") or []) else "unknown",
        ],
        "tom_hypotheses": tom.get("hypotheses", []),
        "open_questions": [
            "timeline",
            "sleep/appetite",
            "social context",
        ],
    }
    dotted_set(env, "vars.case.formulation", formulation)

    m = Message.structured("psy.formulation/v1", formulation)
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 5) Critic / reflexive pass
# -------------------------

CRITIC_SPEC = OpSpec(
    name="psy.critic",
    summary="Reflexive critique of the current formulation (bias check).",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["psy.formulation/v1"], summary="Requires a formulation."),
    },
    out_ports={
        "out": OpPort(name="out", direction="out", schemas=["cog.reflexive_note/v1"], summary="Emits a reflexive note."),
    },
)


@op("psy.critic", spec=CRITIC_SPEC, infer=False)
def psy_critic(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Produce a `cog.reflexive_note/v1` about missing info & alternative hypotheses."""
    formulation = dotted_get(env, "vars.case.formulation", {}) or {}

    note = {
        "note": "Toy critic: check missing variables and avoid overconfident inference.",
        "risks": ["overfitting", "premature closure"],
        "biases": ["confirmation bias", "availability"],
        "alternative_hypotheses": ["contextual stressor", "sleep deprivation"],
    }
    dotted_set(env, "vars.case.critic", note)

    m = Message.structured("cog.reflexive_note/v1", note)
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 6) Revise
# -------------------------

REVISE_SPEC = OpSpec(
    name="psy.revise",
    summary="Revise the formulation using the reflexive note.",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["cog.reflexive_note/v1"], summary="Requires a reflexive note."),
    },
    out_ports={
        "out": OpPort(name="out", direction="out", schemas=["psy.formulation/v1"], summary="Emits revised formulation."),
    },
)


@op("psy.revise", spec=REVISE_SPEC, infer=False)
def psy_revise(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    """Toy revision: add a caution field and an extra question."""
    formulation = dotted_get(env, "vars.case.formulation", {}) or {}
    critic = dotted_get(env, "vars.case.critic", {}) or {}

    revised = dict(formulation)
    revised["caution"] = "Do not treat this as diagnosis; request more context."
    oq = list(revised.get("open_questions", []) or [])
    oq.append("substances / medication")
    revised["open_questions"] = sorted(set(oq))
    revised["critic_summary"] = critic.get("note")

    dotted_set(env, "vars.case.formulation", revised)

    m = Message.structured("psy.formulation/v1", revised)
    _emit(env, m)
    return {"result": m.model_dump(by_alias=True, exclude_none=True)}


# -------------------------
# 7) Finish
# -------------------------

FINISH_SPEC = OpSpec(
    name="psy.finish",
    summary="Render the final formulation into output.text.",
    inferred=False,
    in_ports={
        "in": OpPort(name="in", direction="in", schemas=["psy.formulation/v1"], summary="Requires a formulation."),
    },
    out_ports={},
)


@op("psy.finish", spec=FINISH_SPEC, infer=False)
def psy_finish(p: Dict[str, Any], env: Dict[str, Any], ctx: Any) -> Dict[str, Any]:
    formulation = dotted_get(env, "vars.case.formulation", {}) or {}
    loop_i = dotted_get(env, "vars.loop_i", 0)
    text = (
        "=== Toy formulation (psychology example) ===\n"
        f"loop_i={loop_i}\n"
        f"maintaining_factors={formulation.get('maintaining_factors')}\n"
        f"open_questions={formulation.get('open_questions')}\n"
        f"caution={formulation.get('caution','')}\n"
    )
    dotted_set(env, "output.text", text)
    return {"result": text}
