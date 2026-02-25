from __future__ import annotations

"""Configuration loading for BlockBus projects.

Design goals:
- Zero heavy dependencies (stdlib-only: tomllib in Python 3.11+).
- Human-editable config file (TOML).
- Safe defaults, but overridable per project.

A project config is typically stored at <project_root>/blockbus.toml.

Example:

    [llm]
    provider = "openai"
    model = "gpt-4.1-mini"
    temperature = 0.2
    max_output_tokens = 800

    [memory]
    backend = "sqlite"
    path = "blockbus.db"

    [runtime]
    chain = "rrsw"

Providers:
- openai: uses OpenAIAdapter (requires `blockbus[openai]`).
- custom: load an adapter from a python dotted path "module:object".
  The object must implement `LLMAdapter.generate(request)->dict`.

Memory backends:
- sqlite: uses SqliteMemory (stdlib sqlite3).
- memory: in-memory (for tests).

"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import os

try:
    import tomllib  # Python 3.11+
except Exception:  # pragma: no cover
    tomllib = None  # type: ignore


@dataclass
class LLMConfig:
    provider: str = "openai"
    model: str = "gpt-4.1-mini"
    api_key: str | None = None  # optional (prefer env)
    api_key_env: str = "OPENAI_API_KEY"
    temperature: float = 0.2
    max_output_tokens: int = 800
    # For custom providers
    adapter_path: Optional[str] = None  # "module:obj"


@dataclass
class MemoryConfig:
    backend: str = "sqlite"  # sqlite|memory
    path: str = "blockbus.db"
    # Optional: scope prefixes, retention, etc. can be added later without breaking format.


@dataclass
class OpsConfig:
    modules: list[str] = field(default_factory=list)
    entrypoints_group: str = "blockbus.ops"


@dataclass
class RuntimeConfig:
    chain: str = "rrsw"  # rrsw|pvm_lite|custom
    strict_default: bool = False


@dataclass
class ProjectConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    ops: OpsConfig = field(default_factory=OpsConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ProjectConfig":
        llm = d.get("llm", {}) or {}
        memory = d.get("memory", {}) or {}
        ops = d.get("ops", {}) or {}
        runtime = d.get("runtime", {}) or {}
        return ProjectConfig(
            llm=LLMConfig(
                provider=str(llm.get("provider", "openai")),
                model=str(llm.get("model", "gpt-4.1-mini")),
                temperature=float(llm.get("temperature", 0.2)),
                max_output_tokens=int(llm.get("max_output_tokens", 800)),
                adapter_path=llm.get("adapter_path"),
            ),
            memory=MemoryConfig(
                backend=str(memory.get("backend", "sqlite")),
                path=str(memory.get("path", "blockbus.db")),
            ),
            ops=OpsConfig(
                modules=list(ops.get("modules", []) or []),
                entrypoints_group=str(ops.get("entrypoints_group", "blockbus.ops")),
            ),
            runtime=RuntimeConfig(
                chain=str(runtime.get("chain", "rrsw")),
                strict_default=bool(runtime.get("strict_default", False)),
            ),
        )

    def to_toml(self) -> str:
        # Minimal TOML writer (sufficient for our small config surface).
        def q(s: str) -> str:
            return '"' + s.replace('"', '\"') + '"'

        lines = []
        lines.append("[llm]")
        lines.append(f"provider = {q(self.llm.provider)}")
        lines.append(f"model = {q(self.llm.model)}")
        lines.append(f"temperature = {self.llm.temperature}")
        lines.append(f"max_output_tokens = {self.llm.max_output_tokens}")
        if self.llm.adapter_path:
            lines.append(f"adapter_path = {q(self.llm.adapter_path)}")
        lines.append("")
        lines.append("[memory]")
        lines.append(f"backend = {q(self.memory.backend)}")
        lines.append(f"path = {q(self.memory.path)}")
        lines.append("")
        lines.append("")
        lines.append("[ops]")
        # modules list
        if self.ops.modules:
            mods = ", ".join(q(m) for m in self.ops.modules)
            lines.append(f"modules = [{mods}]")
        lines.append(f"entrypoints_group = {q(self.ops.entrypoints_group)}")
        lines.append("")
        lines.append("[runtime]")
        lines.append(f"chain = {q(self.runtime.chain)}")
        lines.append(f"strict_default = {str(self.runtime.strict_default).lower()}")
        lines.append("")
        return "\n".join(lines)

    @classmethod
    def load(cls, root: Path) -> "ProjectConfig":
        cfg_path = root / "blockbus.toml"
        if not cfg_path.exists():
            # Respect environment-only usage (no project file).
            return ProjectConfig()
        if tomllib is None:  # pragma: no cover
            raise RuntimeError("tomllib not available; use Python >= 3.11.")
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
        return ProjectConfig.from_dict(data)

    def save(self, root: Path) -> Path:
        root.mkdir(parents=True, exist_ok=True)
        cfg_path = root / "blockbus.toml"
        cfg_path.write_text(self.to_toml(), encoding="utf-8")
        return cfg_path


def detect_openai_key() -> bool:
    # Convenience check used by CLI "doctor".
    return bool(os.environ.get("OPENAI_API_KEY"))
