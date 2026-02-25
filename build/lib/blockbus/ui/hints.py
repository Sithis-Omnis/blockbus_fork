from __future__ import annotations

"""UI hints (versioned) for BlockBus.

Why this exists
---------------
`BlockUIMeta` is intentionally strict (`extra='forbid'`). It is designed to
remain small and stable across plugins.

The UI, however, needs additional guidance to implement:
- Normal vs Expert mode behavior
- Which params are "essential" for simple forms
- Where defaults come from (project/profile) so the UI can display inherited
  values and offer "reset to defaults" without hard-coding op names.

This module returns a versioned, UI-only object.
It is not part of Message M schemas.
"""

from typing import Any, Dict, List


def build_ui_hints(project_defaults: Dict[str, Any]) -> Dict[str, Any]:
    """Build UI hints payload.

    The UI can ignore this payload safely (backward compatible).

    Conventions
    -----------
    - defaults_from values are simple dotted refs resolved by the UI:
        - project.llm.default_profile
        - profile.<field>
    """

    # Minimal mode rules. The UI may implement additional local rules.
    modes = {
        "normal": {
            "hide_edge_gates": True,
            "hide_categories": ["Repair"],
        },
        "expert": {
            "hide_edge_gates": False,
            "hide_categories": [],
        },
    }

    ops: Dict[str, Any] = {
        "llm.chat": {
            "essential_params": ["profile", "system", "user", "temperature", "max_tokens", "json_mode"],
            "advanced_params": ["messages", "from_env", "developer", "machine"],
            "param_hints": {
                "system": {"widget": "textarea", "placeholder": "System instructions..."},
                "user": {"widget": "textarea", "placeholder": "User prompt..."},
                "temperature": {"widget": "slider", "min": 0.0, "max": 2.0, "step": 0.1},
                "max_tokens": {"widget": "token_counter", "min": 1, "max": 128000},
                "json_mode": {"widget": "toggle"},
            },
            "defaults_from": {
                "profile": "project.llm.default_profile",
                "system": "profile.system",
                "temperature": "profile.temperature",
                "max_tokens": "profile.max_output_tokens",
                "json_mode": "profile.json_mode_default",
            },
        },
        "llm.prompt": {
            "essential_params": ["profile", "template_file", "from_env", "temperature", "max_tokens", "json_mode"],
            "advanced_params": ["template"],
            "param_hints": {
                "template": {"widget": "code", "language": "handlebars"},
                "temperature": {"widget": "slider", "min": 0.0, "max": 2.0},
                "max_tokens": {"widget": "token_counter"},
            },
            "defaults_from": {
                "profile": "project.llm.default_profile",
                "temperature": "profile.temperature",
                "max_tokens": "profile.max_output_tokens",
                "json_mode": "profile.json_mode_default",
            },
        },
        "tools.call": {
            "essential_params": ["profile", "name"],
            "advanced_params": ["args", "in", "out"],
            "param_hints": {
                "args": {"widget": "code", "language": "json"},
            },
            "defaults_from": {},
        },
        "tools.batch": {
            "essential_params": ["calls", "mode", "parallel", "stop_on_error"],
            "advanced_params": ["emit_per_item", "aggregate", "set_primary", "select_result_path"],
            "param_hints": {
                "calls": {"widget": "code", "language": "json"},
                "mode": {"widget": "select", "options": ["sequential", "parallel"]},
            },
            "defaults_from": {},
        },
        "debug.tap": {
            "essential_params": ["label", "select", "show"],
            "advanced_params": [],
            "param_hints": {
                "show": {"widget": "select", "options": ["text", "json", "both"]},
            },
            "defaults_from": {},
        },
        "output.text": {
            "essential_params": ["select", "default"],
            "advanced_params": [],
            "param_hints": {
                "default": {"widget": "textarea"},
            },
            "defaults_from": {},
        },
        "output.json": {
            "essential_params": ["select", "overwrite"],
            "advanced_params": ["default"],
            "param_hints": {
                "default": {"widget": "code", "language": "json"},
            },
            "defaults_from": {},
        },
        "transduce.extract": {
            "essential_params": ["path", "as"],
            "advanced_params": ["input", "default", "set_primary", "emit_event"],
            "param_hints": {
                "path": {"placeholder": "e.g. payload.structured.items[0].text"},
            },
            "defaults_from": {},
        },
    }

    # Memory ops: keep simple defaults; scopes are user-tunable.
    for nm in [
        "memory.search",
        "memory.add",
        "memory.embed_search",
        "memory.embed_add",
        "memory.hybrid_search",
    ]:
        ops[nm] = {
            "essential_params": ["scope", "query", "k", "text"],
            "advanced_params": ["meta", "data"],
            "param_hints": {
                "query": {"widget": "textarea"},
                "text": {"widget": "textarea"},
                "k": {"widget": "slider", "min": 1, "max": 100},
            },
            "defaults_from": {},
        }

    return {
        "schema": "ui.hints/v1",
        "modes": modes,
        "ops": ops,
        "edges": {
            "normal": {"gate_editor": "hidden"},
            "expert": {"gate_editor": "visible"},
        },
        "project": {
            "llm_default_profile": ((project_defaults.get("llm") or {}).get("default_profile")),
        },
    }
