from __future__ import annotations

"""Optional UI metadata for block palettes.

This module is deliberately NON-NORMATIVE.
------------------------------------------
The runtime kernel must be able to execute circuits even if:
- no UI metadata exists,
- UI plugins are not installed,
- UI plugins are buggy.

UI metadata is meant for no-code editors (ReactFlow/Cytoscape/etc.):
- pretty labels
- palette categories
- icons/colors
- example parameter presets
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class BlockUIMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: str = Field(..., description="Operator name (dot-path)")
    label: Optional[str] = Field(None, description="Human-friendly label")
    category: Optional[str] = Field(None, description="Palette category")
    icon: Optional[str] = Field(None, description="Icon identifier (UI-specific)")
    color: Optional[str] = Field(None, description="Optional color token")

    reset_keys: Optional[list[str]] = Field(None, description="Keys to delete to reset to project defaults (UI-only).")

    # UI helpers (optional)
    docs_url: Optional[str] = None
    examples: Optional[list[Dict[str, Any]]] = None
