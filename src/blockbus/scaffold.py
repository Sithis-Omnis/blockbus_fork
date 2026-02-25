from __future__ import annotations

"""Scaffolding helpers ("craft").

Purpose
-------
Make it easy to create *optional* plugin packs without hardcoding integration.

This module generates:
- an installable Python package (pyproject + src layout)
- a register() hook for ops
- optional schema pack hook
- optional tool provider
- optional UI metadata pack

The generated code is intentionally boring and explicit.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional
import yaml


def normalize_pkg(name: str) -> str:
    s = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in str(name).strip())
    if not s:
        return "blockbus_ext"
    if s[0].isdigit():
        s = "bb_" + s
    return s.lower()


@dataclass
class CraftResult:
    ok: bool
    root: Path
    package: str
    created_files: List[str]
    note: str = ""


def craft_plugin(
    *,
    name: str,
    out_dir: Path,
    ops: Optional[Iterable[str]] = None,
    with_schemas: bool = True,
    with_tools: bool = True,
    with_ui: bool = True,
) -> CraftResult:
    pkg = normalize_pkg(name)
    root = out_dir / pkg
    created: List[str] = []

    root.mkdir(parents=True, exist_ok=True)
    (root / "src" / pkg).mkdir(parents=True, exist_ok=True)

    ops_list = [str(o) for o in (ops or []) if str(o).strip()]
    if not ops_list:
        ops_list = [f"{pkg}.example"]

    # --- pyproject.toml ---
    ep_ops = f"{pkg}.ops:register"
    ep_schemas = f"{pkg}.schemas:register" if with_schemas else ""
    ep_ui = f"{pkg}.ui:register" if with_ui else ""
    ep_tools = f"{pkg}.tools:provider" if with_tools else ""

    pyproject = f"""[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "{pkg}"
version = "0.1.0"
description = "BlockBus plugin pack (ops/schemas/tools/ui)"
readme = "README.md"
requires-python = ">=3.10"
dependencies = ["blockbus"]

[project.entry-points."blockbus.ops"]
{pkg} = "{ep_ops}"
"""
    if with_schemas:
        pyproject += f"\n[project.entry-points.\"blockbus.schemas\"]\n{pkg} = \"{ep_schemas}\"\n"
    if with_ui:
        pyproject += f"\n[project.entry-points.\"blockbus.ui\"]\n{pkg} = \"{ep_ui}\"\n"
    if with_tools:
        pyproject += f"\n[project.entry-points.\"blockbus.tools\"]\n{pkg} = \"{ep_tools}\"\n"

    (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    created.append("pyproject.toml")

    (root / "README.md").write_text(
        f"""# {pkg}\n\nThis is a BlockBus plugin pack.\n\n## Install (editable)\n\n```bash\npip install -e .\n```\n\n## What it provides\n\n- ops: {len(ops_list)}\n- schemas: {'yes' if with_schemas else 'no'}\n- tools provider: {'yes' if with_tools else 'no'}\n- ui metadata: {'yes' if with_ui else 'no'}\n""",
        encoding="utf-8",
    )
    created.append("README.md")

    # --- package __init__.py ---
    (root / "src" / pkg / "__init__.py").write_text(
        "__all__ = []\n",
        encoding="utf-8",
    )
    created.append(f"src/{pkg}/__init__.py")

    # --- ops.py ---
    ops_py = [
        "from __future__ import annotations\n",
        "from typing import Any, Dict\n",
        "from blockbus.ops import op, OperatorRegistry\n",
        "\n",
        "# You can implement ops either using the @op decorator (global)\n",
        "# or by registering into the provided registry in register().\n",
        "\n",
    ]
    for o in ops_list:
        fn = o.split(".")[-1].replace("-", "_")
        ops_py += [
            f"@op(\"{o}\")\n",
            f"def {fn}(params: Dict[str, Any], state: Dict[str, Any], ctx: Any) -> Dict[str, Any]:\n",
            f"    \"\"\"TODO: implement op '{o}'.\n\n    Return a dict like: {{'result': ...}} or {{'set': {{'path': value}}}}\n    \"\"\"\n",
            "    raise NotImplementedError\n\n",
        ]

    ops_py += [
        "def register(registry: OperatorRegistry) -> None:\n",
        "    \"\"\"Entry point hook for blockbus.ops\n\n    This function is called with a per-project registry.\n    If you used @op decorators above, they are already globally registered;\n    we still mirror them into the project registry for convenience.\n    \"\"\"\n",
        "    try:\n",
        "        from blockbus.ops.registry import GLOBAL_OPS\n",
        "        for _name, meta in GLOBAL_OPS.list().items():\n",
        "            if registry.get(meta.name) is None:\n",
        "                registry.register_meta(meta)\n",
        "    except Exception:\n",
        "        return\n",
    ]
    (root / "src" / pkg / "ops.py").write_text("".join(ops_py), encoding="utf-8")
    created.append(f"src/{pkg}/ops.py")

    # --- schemas.py ---
    if with_schemas:
        schemas_py = f"""from __future__ import annotations\n\nfrom typing import Any, Dict\nfrom pydantic import Field\n\nfrom blockbus.schemas.core import StructuredBase\n\n\nclass ExampleSchemaV1(StructuredBase):\n    schema_uri: str = Field(\"{pkg}.example/v1\", alias=\"schema\")\n    text: str\n\n\ndef register(registry) -> None:\n    \"\"\"Entry point hook for blockbus.schemas\n\n    Register your StructuredBase subclasses here.\n    \"\"\"\n    try:\n        registry.register(ExampleSchemaV1)\n    except Exception:\n        pass\n"""
        (root / "src" / pkg / "schemas.py").write_text(schemas_py, encoding="utf-8")
        created.append(f"src/{pkg}/schemas.py")

    # --- ui.py ---
    if with_ui:
        ui_py = f"""from __future__ import annotations\n\nfrom blockbus.ui import BlockUIMeta\n\n\ndef register(registry) -> None:\n    \"\"\"Entry point hook for blockbus.ui\n\n    UI metadata is optional and must never break the runtime.\n    \"\"\"\n    try:\n        registry.register(BlockUIMeta(op=\"{ops_list[0]}\", label=\"Example block\", category=\"Examples\"))\n    except Exception:\n        return\n"""
        (root / "src" / pkg / "ui.py").write_text(ui_py, encoding="utf-8")
        created.append(f"src/{pkg}/ui.py")

    # --- tools.py ---
    if with_tools:
        tools_py = f"""from __future__ import annotations\n\nfrom dataclasses import dataclass\nfrom typing import Any, Dict\nfrom collections.abc import Iterable\n\n\n@dataclass\nclass Provider:\n    name: str = \"{pkg}\"\n\n    def list_tools(self) -> Iterable[str]:\n        return [\"{pkg}.echo\"]\n\n    def call_tool(self, tool_name: str, args: Dict[str, Any]) -> Any:\n        if tool_name == \"{pkg}.echo\":\n            return {{\"ok\": True, \"args\": args}}\n        raise KeyError(tool_name)\n\n\ndef provider() -> Provider:\n    \"\"\"Entry point hook for blockbus.tools\n\n    Return a ToolProvider instance.\n    \"\"\"\n    return Provider()\n"""
        (root / "src" / pkg / "tools.py").write_text(tools_py, encoding="utf-8")
        created.append(f"src/{pkg}/tools.py")

    note = "Created plugin skeleton. Install it with: pip install -e ."
    return CraftResult(ok=True, root=root, package=pkg, created_files=created, note=note)


def craft_local_ops(*, project_root: Path, module: str, ops: Iterable[str]) -> Path:
    """Create a local module inside a project for missing ops.

    This is a pragmatic 'autofix' path: it does NOT require packaging/install.
    """
    pkg_parts = [p for p in module.split(".") if p]
    if not pkg_parts:
        pkg_parts = ["ops", "local_ops"]
    # Ensure packages
    cur = project_root
    for i, part in enumerate(pkg_parts[:-1]):
        cur = cur / part
        cur.mkdir(parents=True, exist_ok=True)
        init = cur / "__init__.py"
        if not init.exists():
            init.write_text("__all__ = []\n", encoding="utf-8")

    fname = pkg_parts[-1] + ".py"
    target = cur / fname

    lines = [
        "from __future__ import annotations\n\n",
        "from typing import Any, Dict\n",
        "from blockbus.ops import op\n\n",
    ]
    for o in ops:
        fn = str(o).split(".")[-1].replace("-", "_")
        lines += [
            f"@op(\"{o}\")\n",
            f"def {fn}(params: Dict[str, Any], state: Dict[str, Any], ctx: Any) -> Dict[str, Any]:\n",
            f"    \"\"\"TODO: implement op '{o}'.\n\n    This stub was generated by `blockbus doctor --craft-local`.\n    \"\"\"\n",
            "    raise NotImplementedError\n\n",
        ]
    target.write_text("".join(lines), encoding="utf-8")
    return target


@dataclass
class ProjectTemplate:
    name: str
    summary: str
    files: Dict[str, str]

TEMPLATES: Dict[str, ProjectTemplate] = {
    "chat_agent": ProjectTemplate(
        name="chat_agent",
        summary="Basic LLM chat with history and memory.",
        files={
            "circuits/chat.yaml": """version: 1
steps:
  - input.normalize: {}
  - memory.search:
      in:
        scope: "private:chat"
        query: "$input.text"
        k: 6
      out:
        text: memory.context
  - llm.chat:
      system: "You are a helpful assistant. Use memory when relevant.\n\nMemory:\n{{memory.context}}"
      user: "$input.text"
      out:
        text: output.text
  - memory.add:
      in:
        scope: "private:chat"
        text: "$output.text"
  - output.text: {}
""",
            "prompts/chat.prompt": "You are a helpful assistant.\n\nContext:\n{{memory.context}}\n\nUser: {{input.text}}\nAssistant:",
        }
    ),
    "reviewer_team": ProjectTemplate(
        name="reviewer_team",
        summary="Reviewer pattern (writer + reviewer team).",
        files={
            "circuits/team.yaml": """version: 1
steps:
  - input.normalize: {}
  - llm.chat:
      id: writer
      system: "You are a creative writer."
      user: "$input.text"
      out:
        text: vars.draft
  - llm.chat:
      id: reviewer
      system: "You are a critical reviewer. Review the following draft."
      user: "Draft to review:\n{{vars.draft}}"
      out:
        text: output.text
  - output.text: {}
""",
        }
    )
}

def apply_template(template_name: str, root: Path) -> List[str]:
    tpl = TEMPLATES.get(template_name)
    if not tpl:
        raise ValueError(f"Template not found: {template_name}")

    created = []
    for rel_path, content in tpl.files.items():
        p = root / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        created.append(rel_path)
    return created
