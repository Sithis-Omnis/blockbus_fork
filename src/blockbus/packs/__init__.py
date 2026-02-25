"""Pack discovery & install helpers.

Packs are optional Python packages that expose BlockBus entrypoints:

- blockbus.ops
- blockbus.schemas
- blockbus.tools
- blockbus.ui

Optionally, a pack can also expose a manifest entrypoint:

- blockbus.pack

This module is intentionally small and best-effort.
"""

from .manifest import PackManifest
from .discovery import discover_pack_manifests, discover_pack_ids

__all__ = ["PackManifest", "discover_pack_manifests", "discover_pack_ids"]
