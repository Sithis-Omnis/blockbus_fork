from __future__ import annotations

"""UI/catalog export.

This module produces a single JSON object that a graphical editor can consume:
- available ops (built-ins + plugins)
- op specs (params schema + ports)
- optional UI palette metadata (best-effort)
- known structured schemas

This is NON-NORMATIVE: the runtime does not depend on it.

v28-D1: enrich export with provenance info (origin dist/group/entrypoint).
"""

from datetime import datetime, timezone
from typing import Any, Dict

from .project import Project


def _origin_obj(meta: Any) -> Dict[str, str]:
    """Normalize origin fields to a stable object."""
    return {
        "dist": str(getattr(meta, "origin_dist", "") or ""),
        "group": str(getattr(meta, "origin_group", "") or ""),
        "ep_name": str(getattr(meta, "origin_ep_name", "") or ""),
    }


def build_ui_catalog(project: Project, *, include_ui: bool = True, include_schemas: bool = True) -> Dict[str, Any]:
    """Build a UI-ready catalog dict for a project.

    The output is designed for no-code editors (ReactFlow/Cytoscape/etc.) to
    populate a block palette and parameter forms.

    It is best-effort: missing UI metadata or missing specs does not raise.
    """
    # Ensure UI registry is loaded only if requested.
    ui_reg = None
    ui_errors = []
    if include_ui:
        try:
            ui_reg = project.ui
            if ui_reg is not None:
                try:
                    ui_reg.ensure_loaded()
                except Exception:
                    pass
                ui_errors = [
                    {"provider": e.provider, "error": e.error}
                    for e in getattr(ui_reg, "provider_errors", []) or []
                ]
        except Exception:
            ui_reg = None

    ops_out = []
    try:
        items = project.ops.list()
    except Exception:
        items = {}
    for name in sorted(items.keys()):
        meta = items[name]
        spec = meta.spec.model_dump() if getattr(meta, "spec", None) is not None else None
        ui = None
        if ui_reg is not None:
            try:
                m = ui_reg.get(name)
                if m is not None:
                    ui = m.model_dump()
                    # Add UI provenance without touching BlockUIMeta schema.
                    try:
                        if hasattr(ui_reg, "origin_for"):
                            ui["origin"] = ui_reg.origin_for(name).to_obj()  # type: ignore[attr-defined]
                    except Exception:
                        pass
            except Exception:
                ui = None
        ops_out.append(
            {
                "name": name,
                # Preserve legacy broad kind (builtin/plugin/local)
                "origin_kind": getattr(meta, "origin", "plugin"),
                # New provenance object (dist/group/entrypoint)
                "origin": _origin_obj(meta),
                "module": getattr(meta, "module", None),
                "doc": getattr(meta, "doc", "") or "",
                "spec": spec,
                "ui": ui,
            }
        )

    schemas_out: list[Any] = []
    if include_schemas:
        try:
            if hasattr(project.schemas, "list_items"):
                schemas_out = project.schemas.list_items()  # [{uri, origin}]
            else:
                schemas_out = [{"uri": u, "origin": {"dist": "", "group": "", "ep_name": ""}} for u in project.schemas.list_uris()]
        except Exception:
            schemas_out = []

    # Tools (best-effort): include names + providers + optional ToolSpec payloads.
    tools_out = []
    try:
        tools = project.tools.list(include_providers=True)
    except Exception:
        tools = {}
    # Specs are only guaranteed for local tools.
    try:
        specs = project.tools.list_specs() if hasattr(project.tools, "list_specs") else {}
    except Exception:
        specs = {}
    for tname in sorted(tools.keys()):
        info = tools[tname]
        origin = {"dist": "", "group": "", "ep_name": ""}
        try:
            if hasattr(project.tools, "origin_for"):
                origin = project.tools.origin_for(tname).to_obj()  # type: ignore[attr-defined]
        except Exception:
            origin = {"dist": "", "group": "", "ep_name": ""}
        tools_out.append(
            {
                "name": tname,
                "provider": getattr(info, "provider", "local"),
                "origin": origin,
                "spec": specs.get(tname),
            }
        )

    return {
        "catalog_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": {"root": str(project.root)},
        "ops": ops_out,
        "tools": tools_out,
        "schemas": schemas_out,
        "ui_provider_errors": ui_errors,
    }
