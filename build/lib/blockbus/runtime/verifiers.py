from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..schemas.core import ActV1
from .scene import Scene


@dataclass
class VerificationResult:
    passed: bool
    reasons: List[str] = field(default_factory=list)
    risk_flags: List[str] = field(default_factory=list)
    annotations: dict = field(default_factory=dict)


class ActVerifier:
    """PVM-lite verifier. Enforces invariants without being 'security-only'."""

    def verify(self, scene: Scene, act: ActV1) -> VerificationResult:
        reasons: List[str] = []
        risk_flags: List[str] = []

        # I2: "fact" requires evidence link
        status = act.inputs.get("epistemic_status") or act.inputs.get("status")
        if status == "fact":
            provided = list(act.proof.provided or [])
            # accept evidence IDs OR refs like "evid:123"
            if len(provided) < 1:
                reasons.append("I2: fact requires >=1 evidence link (act.proof.provided).")

        # I3: external actions and shared writes require consent token
        for eff in act.effects:
            if eff.startswith("call:"):
                token = act.inputs.get("consent_token")
                if not scene.has_consent("external", token):
                    reasons.append("I3: external tool call requires consent token (scope=external).")
                    risk_flags.append("missing_consent")
            if eff.startswith("write:memory.family"):
                token = act.inputs.get("consent_token")
                if not scene.has_consent("family", token):
                    reasons.append("I3: writing family memory requires consent token (scope=family).")
                    risk_flags.append("missing_consent")

        # I5: ToM statements require a declared perspective_id
        if act.op in {"MODEL_OTHER", "PROJECT", "PREDICT", "ALIGN", "DISAGREE"}:
            pid = act.inputs.get("perspective_id")
            if not pid:
                reasons.append("I5: ToM act requires perspective_id.")
                risk_flags.append("tom_undeclared")

        # budget checks (simple)
        if scene.state.policy.mode == "strict":
            # In strict mode, ban unknown effects
            for eff in act.effects:
                if not _is_effect_known(eff):
                    reasons.append(f"Unknown effect in strict mode: {eff}")
                    risk_flags.append("unknown_effect")

        return VerificationResult(passed=len(reasons) == 0, reasons=reasons, risk_flags=risk_flags)


def _is_effect_known(effect: str) -> bool:
    known_prefixes = (
        "call:",
        "write:memory.private",
        "write:memory.family",
        "emit:",
    )
    return effect.startswith(known_prefixes)
