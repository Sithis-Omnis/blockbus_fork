"""Generate a default ui_catalog for the optional BlockBus UI.

This is best-effort and intentionally conservative:
- creates a temporary minimal BlockBus project (Project.init)
- builds a UI catalog from that project
- filters to built-in ops only (origin == "builtin")
- writes to ui/public/ui_catalog.default.json

Run from repo root:
    python scripts/generate_default_ui_catalog.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from blockbus.project import Project
from blockbus.catalog_ui import build_ui_catalog


OUT_PATH = Path(__file__).resolve().parents[1] / "ui" / "public" / "ui_catalog.default.json"


def main() -> int:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="blockbus_default_catalog_") as td:
        root = Path(td)
        # provider="none" avoids accidental API calls; this is only catalog generation.
        Project.init(root, provider="none", model="")
        proj = Project.load(root)
        cat = build_ui_catalog(proj, include_ui=True, include_schemas=True)

        # Keep built-ins only for the shipped default palette.
        ops = cat.get("ops", []) or []
        builtins = [o for o in ops if (o.get("origin") or "") == "builtin"]
        cat["ops"] = builtins
        cat["default_catalog"] = True

        OUT_PATH.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[ok] wrote {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
