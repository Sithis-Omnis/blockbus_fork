"""Chains: configurable 'enchainements' of cognitive stages.

A Chain is higher-level orchestration. It may call the PVM-lite core (compile->verify->execute)
and optionally add Router/Reflexive/Strict/Writer stages.

This keeps the runtime flexible: you can swap chains without changing core components.
"""

from .base import Chain
from .pvm_lite import PvmLiteChain
from .rrsw import RRSWChain

__all__ = ["Chain", "PvmLiteChain", "RRSWChain"]
