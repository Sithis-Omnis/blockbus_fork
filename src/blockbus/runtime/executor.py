from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ..message import Message, Payload, Epistemic, Meta, Sender, Refs
from ..schemas.core import ActV1, ToolCallV1, ToolResultV1, MemoryOpV1
from ..utils import now_iso
from ..tools import ToolRegistry
from .memory import MemoryBackend
from .scene import Scene


@dataclass
class ActExecutor:
    tools: ToolRegistry
    memory: MemoryBackend

    def execute(self, scene: Scene, acts: List[ActV1]) -> List[Message]:
        out: List[Message] = []
        for act in acts:
            for eff in act.effects:
                if eff.startswith("call:"):
                    tool_name = eff.split(":", 1)[1]
                    out.extend(self._run_tool(scene, act, tool_name))
                elif eff.startswith("write:memory."):
                    scope = eff.split("write:memory.", 1)[1]
                    out.extend(self._write_memory(scene, act, scope))
        return out

    def _run_tool(self, scene: Scene, act: ActV1, tool_name: str) -> List[Message]:
        call = ToolCallV1(tool_name=tool_name, args=act.inputs)
        m_call = Message(
            meta=Meta(sender=Sender(kind="agent", id="executor"), trace_id=scene.trace_id, scene_id=scene.scene_id),
            epistemic=Epistemic(mode="command"),
            payload=Payload.structured_payload(call),
            refs=Refs(acts=[act.act_id]),
        )
        try:
            result = self.tools.call(tool_name, act.inputs)
            m_res = Message(
                meta=Meta(sender=Sender(kind="tool", id=tool_name), trace_id=scene.trace_id, scene_id=scene.scene_id),
                epistemic=Epistemic(mode="report"),
                payload=Payload.structured_payload(ToolResultV1(tool_name=tool_name, status="ok", result=result)),
                refs=Refs(acts=[act.act_id]),
            )
            return [m_call, m_res]
        except Exception as e:
            m_res = Message(
                meta=Meta(sender=Sender(kind="tool", id=tool_name), trace_id=scene.trace_id, scene_id=scene.scene_id),
                epistemic=Epistemic(mode="error"),
                payload=Payload.structured_payload(ToolResultV1(tool_name=tool_name, status="failed", result={"error": str(e)})),
                refs=Refs(acts=[act.act_id]),
            )
            return [m_call, m_res]

    def _write_memory(self, scene: Scene, act: ActV1, scope: str) -> List[Message]:
        item = {"act_id": act.act_id, "op": act.op, "inputs": act.inputs, "ts": now_iso()}
        mid = self.memory.write(scope, item)
        mop = MemoryOpV1(op="write", scope=scope, items=[{"id": mid, **item}])
        m = Message(
            meta=Meta(sender=Sender(kind="agent", id="executor"), trace_id=scene.trace_id, scene_id=scene.scene_id),
            epistemic=Epistemic(mode="report"),
            payload=Payload.structured_payload(mop),
            refs=Refs(acts=[act.act_id]),
        )
        return [m]
