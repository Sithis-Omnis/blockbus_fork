"""Structured payload schemas for BlockBus.

- `core` contains the canonical Message M schemas shipped by the stable core.
- `cog` contains *optional* cognitive/ToM reference schemas (not auto-registered).
"""

from .core import *  # noqa: F401,F403
from .cog import *  # noqa: F401,F403
