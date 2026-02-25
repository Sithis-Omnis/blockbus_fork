from __future__ import annotations

"""Pack manifest for blockbus-fs.

The manifest is loaded via entrypoint group: `blockbus.pack`.
It describes what the distribution provides and which capabilities it requires.
"""

from typing import Any, Dict


def get_manifest() -> Dict[str, Any]:
    # Compatible with blockbus.packs.manifest.PackManifest.from_obj
    return {
        "package": "blockbus-fs",
        "version": "0.1.0",
        "summary": "Sandboxed filesystem tools for BlockBus.",
        "provides": {"tools": True},
        "entrypoints": {"blockbus.pack": "fs", "blockbus.tools": "fs"},
        "capabilities": ["filesystem"],
        "aliases": ["fs", "blockbus-fs"],
        "homepage": "",
        "license": "MIT",
    }
