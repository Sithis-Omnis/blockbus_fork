from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class PackManifest:
    package: str
    version: str = ""
    aliases: List[str] = None  # type: ignore
    summary: str = ""
    provides: Dict[str, bool] = None  # type: ignore
    entrypoints: Dict[str, str] = None  # type: ignore
    capabilities: List[str] = None  # type: ignore
    homepage: str = ""
    license: str = ""

    def __post_init__(self):
        if self.aliases is None:
            self.aliases = []
        if self.provides is None:
            self.provides = {}
        if self.entrypoints is None:
            self.entrypoints = {}
        if self.capabilities is None:
            self.capabilities = []

    @staticmethod
    def from_obj(obj: Any) -> Optional["PackManifest"]:
        if isinstance(obj, PackManifest):
            return obj
        if not isinstance(obj, dict):
            return None
        pkg = str(obj.get("package") or "").strip()
        if not pkg:
            return None
        return PackManifest(
            package=pkg,
            version=str(obj.get("version") or ""),
            aliases=[str(x) for x in (obj.get("aliases") or []) if str(x).strip()],
            summary=str(obj.get("summary") or ""),
            provides=dict(obj.get("provides") or {}),
            entrypoints=dict(obj.get("entrypoints") or {}),
            capabilities=[str(x) for x in (obj.get("capabilities") or []) if str(x).strip()],
            homepage=str(obj.get("homepage") or ""),
            license=str(obj.get("license") or ""),
        )

    def to_obj(self) -> Dict[str, Any]:
        return {
            "package": self.package,
            "version": self.version,
            "aliases": list(self.aliases or []),
            "summary": self.summary,
            "provides": dict(self.provides or {}),
            "entrypoints": dict(self.entrypoints or {}),
            "capabilities": list(self.capabilities or []),
            "homepage": self.homepage,
            "license": self.license,
        }
