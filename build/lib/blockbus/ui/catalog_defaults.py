from __future__ import annotations

"""UI helpers: expose project defaults safely.

The UI needs enough information to prefill simple forms and offer
"reset to project defaults" without writing those defaults back into the graph.

This module returns *non-secret* configuration only (never API keys).
"""

from typing import Any, Dict

from ..project import Project


def project_defaults(project: Project) -> Dict[str, Any]:
    llm_profiles: Dict[str, Dict[str, Any]] = {}
    for name, prof in (project.llm_profiles or {}).items():
        llm_profiles[str(name)] = {
            "provider": prof.provider,
            "model": prof.model,
            "base_url": prof.base_url,
            "api_key_env": prof.api_key_env,
            "temperature": prof.temperature,
            "max_output_tokens": prof.max_output_tokens,
            "system": getattr(prof, "system", ""),
            "json_mode_default": bool(getattr(prof, "json_mode_default", False)),
        }

    tools_profiles: Dict[str, Dict[str, Any]] = {}
    for name, tp in (project.tool_profiles or {}).items():
        tools_profiles[str(name)] = {"tool": tp.tool, "state": dict(tp.state or {})}

    return {
        "plugins": {"allow": list(project.plugin_allow or [])},
        "llm": {"default_profile": project.llm_default_profile, "profiles": llm_profiles},
        "tools": {"profiles": tools_profiles},
        "paths": {
            "root": str(project.root),
            "prompts": str(project.root / "prompts"),
            "circuits": str(project.root / "circuits"),
        },
    }
