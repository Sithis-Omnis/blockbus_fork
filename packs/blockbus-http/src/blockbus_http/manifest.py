from __future__ import annotations

"""Pack manifest for blockbus-http.

Loaded via entrypoint group `blockbus.pack`.
Declares capability `network`.
"""

from typing import Any, Dict


def get_manifest() -> Dict[str, Any]:
    return {
        "package": "blockbus-http",
        "version": "0.1.0",
        "summary": "SSRF-resistant HTTP/network tools for BlockBus.",
        "provides": {"tools": True},
        "entrypoints": {"blockbus.pack": "http", "blockbus.tools": "http"},
        "capabilities": ["network"],
        "aliases": ["http", "blockbus-http"],
        "homepage": "",
        "license": "MIT",
    }
