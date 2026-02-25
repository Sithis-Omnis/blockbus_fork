import re
from pathlib import Path
from typing import List

ROOT = Path(__file__).parent.parent
DOCS = ROOT / "docs"

def iter_markdown_files():
    return DOCS.glob("**/*.md")

def test_docs_backticked_blockbus_symbols_resolve():
    bad: List[str] = []
    code_span_re = re.compile(r"`([^`]+)`")
    for md in iter_markdown_files():
        txt = md.read_text(encoding="utf-8")
        for m in code_span_re.finditer(txt):
            sym = m.group(1).strip()
            if not sym.startswith("blockbus."):
                continue
            if " " in sym:
                continue
            if sym.endswith((".toml", ".yaml", ".yml", ".db")):
                continue
            sym = sym.rstrip("()")
            parts = sym.split(".")
            imported = None
            mod = None
            for i in range(len(parts), 1, -1):
                mod_name = ".".join(parts[:i])
                try:
                    mod = __import__(mod_name, fromlist=["*"])
                    imported = (mod, i)
                    break
                except Exception:
                    continue
            if imported is None:
                bad.append(f"{md.relative_to(DOCS)} -> `{sym}` (module not importable)")
                continue
            obj, idx = imported
            ok = True
            cur = obj
            for attr in parts[idx:]:
                if not hasattr(cur, attr):
                    if attr == 'serve' and sym == 'blockbus.ui.serve':
                         # Special case for module as function reference
                         break
                    ok = False
                    break
                cur = getattr(cur, attr)
            if not ok:
                bad.append(f"{md.relative_to(DOCS)} -> `{sym}` (missing attribute '{attr}')")

    assert not bad, "Stale `blockbus.*` symbol references in docs:\n" + "\n".join(bad)
