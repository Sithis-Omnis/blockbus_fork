from __future__ import annotations

from typing import List
from ..message import Message, Payload, Epistemic, Meta, Sender, Refs
from ..schemas.core import ActV1, DecisionV1, PolicyDecisionV1, ModulationDeltaV1, ClaimsPackV1
from ..utils import new_id
from ..runtime.scene import Scene

def act_message(scene: Scene, act: ActV1, sender_id: str = "compiler") -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id=sender_id), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="plan", status="plan"),
        payload=Payload.structured_payload(act),
        refs=Refs(acts=[act.act_id]),
    )

def decision_message(scene: Scene, act: ActV1, reasons: List[str], flags: List[str]) -> Message:
    d = DecisionV1(decision="reject_act", rationale_refs=[act.act_id], risk_flags=flags)
    return Message(
        meta=Meta(sender=Sender(kind="system", id="verifier"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation"),
        payload=Payload.structured_payload(d),
        refs=Refs(acts=[act.act_id]),
    )

def policy_message(scene: Scene, policy: PolicyDecisionV1, sender_id: str = "router") -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id=sender_id), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation", status="plan"),
        payload=Payload.structured_payload(policy),
        refs=Refs(),
    )

def modulation_message(scene: Scene, delta: ModulationDeltaV1, sender_id: str = "router") -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id=sender_id), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation", status="plan"),
        payload=Payload.structured_payload(delta),
        refs=Refs(),
    )

def claims_pack_message(scene: Scene, pack: ClaimsPackV1, sender_id: str = "reflexive") -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id=sender_id), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation", status="hypothesis"),
        payload=Payload.structured_payload(pack),
        refs=Refs(),
    )

def ask_clarification_act(scene: Scene, question: str) -> ActV1:
    return ActV1(
        act_id=new_id(),
        op="ASK_CLARIFICATION",
        inputs={"question": question},
        effects=["emit:user.question"],
        commit_rule="VERIFIED",
    )
