from __future__ import annotations

from typing import Protocol, List, Optional, Any

from ..message import Message
from ..runtime.scene import Scene

class Chain(Protocol):
    """A Chain is an 'enchainement' of stages.

    It receives (scene, incoming message) and must return at least one user-facing message.
    It may append intermediate structured events to scene.trace (recommended for auditability).
    """

    name: str

    def run(self, runner: Any, scene: Scene, incoming: Message) -> List[Message]:
        ...
