"""Generate a quick review report for the shipped default UI catalog.

Run from repo root:
    python scripts/review_default_ui_catalog.py

Outputs:
    docs/ui/ui_catalog_default_review.md
"""

from __future__ import annotations

import json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "ui" / "public" / "ui_catalog.default.json"
OUT = ROOT / "docs" / "ui" / "ui_catalog_default_review.md"


def cat_of(op: dict) -> str:
    ui = op.get("ui") or {}
    c = (ui.get("category") or "Other").strip() or "Other"
    # mimic UI normalization lightly
    low = c.lower()
    if "llm" in low:
        return "LLM"
    if "core" in low:
        return "Core"
    if "tool" in low:
        return "Tools"
    if "memory" in low:
        return "Memory"
    if "flow" in low:
        return "Flow"
    return c


def main() -> int:
    if not CATALOG.exists():
        raise SystemExit(f"missing: {CATALOG} (run generate_default_ui_catalog.py first)")

    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    ops = cat.get("ops", []) or []

    by_cat = defaultdict(list)
    for o in ops:
        by_cat[cat_of(o)].append(o)

    # Sort categories and ops
    cats = sorted(by_cat.keys())
    for c in cats:
        by_cat[c] = sorted(by_cat[c], key=lambda x: (x.get("ui", {}) or {}).get("label") or x.get("name", ""))

    lines = []
    lines.append("# ui_catalog.default.json — revue (v18)\n")
    lines.append(f"Généré depuis le code BlockBus. Ops: **{len(ops)}**.\n")

    lines.append("## Blocs inclus (par catégorie)\n")
    for c in cats:
        lines.append(f"### {c}\n")
        for o in by_cat[c]:
            name = o.get("name")
            label = (o.get("ui") or {}).get("label") or name
            spec = o.get("spec") or {}
            has_schema = bool(spec.get("inputs_schema"))
            in_ports = list((spec.get("in_ports") or {}).keys())
            out_ports = list((spec.get("out_ports") or {}).keys())
            lines.append(
                f"- **{label}** (`{name}`) — inputs_schema: {'yes' if has_schema else 'no'}; "
                f"in_ports: {', '.join(in_ports) if in_ports else '-'}; out_ports: {', '.join(out_ports) if out_ports else '-'}"
            )
        lines.append("")

    lines.append("## Connexions typiques (patterns)\n")
    lines.append(
        "Ces connexions sont principalement **state-based** (via `in/out` + dotted paths dans l’état), "
        "pas un câblage strictement typé par ports.\n"
    )

    lines.append("### Chat classique (pattern de base)\n")
    lines.append("`input.normalize` → `memory.search` → `llm.prompt` → `memory.add` → `output.text`\n")

    lines.append("### Prompt-file (édition/sauvegarde)\n")
    lines.append("`prompt.load` → `prompt.edit` → `prompt.save`\n")

    lines.append("### Mémoire sémantique (vector)\n")
    lines.append("`memory.embed_add` → `memory.embed_search`\n")

    lines.append("### Hybrid search + chat\n")
    lines.append("`memory.hybrid_search` → `llm.chat`\n")

    lines.append("### Guard JSON avant tool / LLM\n")
    lines.append("`guards.json_parse` → (`tools.call` ou `llm.chat`)\n")

    lines.append("## Limites actuelles (important pour l’UI)\n")
    lines.append(
        "Dans ce catalog, seuls **`llm.*`** et **`tools.call`** déclarent des `out_ports` structurés "
        "(`llm.output/v1`, `tool.result/v1`). Quelques built-ins (ex: `memory.add`, `guards.json_parse`, `output.text`) "
        "déclarent maintenant des `in_ports`, ce qui permet à l’UI d’auto-ajouter une gate **`port_contract`** sur certaines edges. "
        "Cela ne remplace pas (encore) un câblage strictement typé, mais ajoute un garde-fou utile.\n"
    )

    lines.append("## Recommandation itération suivante\n")
    lines.append(
        "Compléter `OpSpec.in_ports/out_ports` pour davantage de built-ins (ex: `memory.search`, `prompt.*`, etc.), "
        "puis ajouter côté UI un mode **auto-connect** (suggestion d’edges + auto-gate `port_contract`) basé sur ces ports.\n"
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"[ok] wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
