#!/usr/bin/env python3
"""Generate source inventory docs directly from the codebase.

This tool exists to keep documentation honest:
- Every module under src/ is listed.
- Every class/function/method is inventoried with signature + docstring (if any).
- A "black book" lists definitions that appear unused by static scan.

The output is intentionally conservative: anything dynamic (entrypoints, decorators,
Typer commands, Pydantic validators) is treated as "framework-used".

Run:
  python scripts/doc_inventory.py
"""

from __future__ import annotations

import ast
import os
import re
import json
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DOCS_AUDIT = ROOT / "docs" / "audit"


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore")


def decorator_str(d: ast.AST) -> str:
    if isinstance(d, ast.Call):
        return decorator_str(d.func)
    if isinstance(d, ast.Attribute):
        return decorator_str(d.value) + "." + d.attr
    if isinstance(d, ast.Name):
        return d.id
    if isinstance(d, ast.Subscript):
        return decorator_str(d.value)
    return d.__class__.__name__


def signature_from_node(node: ast.AST) -> str:
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return ""
    a = node.args
    parts: List[str] = []
    for arg in getattr(a, "posonlyargs", []):
        parts.append(arg.arg)
    for arg in a.args:
        parts.append(arg.arg)
    if a.vararg:
        parts.append("*" + a.vararg.arg)
    if a.kwonlyargs:
        if not a.vararg:
            parts.append("*")
        for arg in a.kwonlyargs:
            parts.append(arg.arg)
    if a.kwarg:
        parts.append("**" + a.kwarg.arg)
    return "(" + ", ".join(parts) + ")"


@dataclass
class DefRec:
    file: str
    kind: str
    qual: str
    name: str
    lineno: int
    sig: str
    decorators: List[str]
    doc: str
    status: str = ""
    notes: str = ""


class DefCollector(ast.NodeVisitor):
    def __init__(self):
        self.class_stack: List[str] = []
        self.defs: List[Tuple[str, str, int, ast.AST]] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        qual = ".".join(self.class_stack + [node.name]) if self.class_stack else node.name
        self.defs.append(("method" if self.class_stack else "function", qual, node.lineno, node))
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        qual = ".".join(self.class_stack + [node.name]) if self.class_stack else node.name
        self.defs.append(("asyncmethod" if self.class_stack else "asyncfunction", qual, node.lineno, node))
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        qual = ".".join(self.class_stack + [node.name]) if self.class_stack else node.name
        self.defs.append(("class", qual, node.lineno, node))
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()


FRAMEWORK_DECORATORS = {
    "op",
    "field_validator",
    "model_validator",
    "root_validator",
    "validator",
}


def is_framework_used(decorators: List[str]) -> bool:
    for d in decorators:
        if d in FRAMEWORK_DECORATORS:
            return True
        # Typer patterns
        if d.endswith(".command") or d.endswith(".callback") or ".command" in d:
            return True
    return False


def build_corpus(py_files: List[Path]) -> Dict[Path, str]:
    return {p: read_text(p) for p in py_files}


def count_occurrences(pattern: re.Pattern, corpus: Dict[Path, str], *, exclude: Optional[Path] = None) -> int:
    c = 0
    for p, txt in corpus.items():
        if exclude is not None and p == exclude:
            continue
        c += len(pattern.findall(txt))
    return c


def module_name_from_path(p: Path) -> str:
    rel = p.relative_to(SRC)
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]  # strip .py
    return ".".join(["blockbus"] + parts[1:]) if parts and parts[0] == "blockbus" else ".".join(parts)


def main() -> int:
    DOCS_AUDIT.mkdir(parents=True, exist_ok=True)

    src_py = sorted(SRC.rglob("*.py"))
    all_py = sorted(ROOT.rglob("*.py"))

    corpus_all = build_corpus(all_py)
    corpus_src = {p: corpus_all[p] for p in all_py if p.is_relative_to(SRC)}
    corpus_tests = {p: corpus_all[p] for p in all_py if p.parts and p.parts[-2] == "tests" or ("/tests/" in str(p))}

    # Parse modules + defs
    inv: Dict[str, Any] = {"modules": []}
    black: List[Dict[str, Any]] = []

    # Index doc
    index_lines: List[str] = [
        "# Source index (auto-generated)",
        "",
        "This inventory is generated from the code under `src/`. Do not edit by hand.",
        "", 
        "## Modules",
        "",
    ]

    for p in src_py:
        rel = p.relative_to(ROOT).as_posix()
        mod = module_name_from_path(p)
        txt = corpus_all[p]
        try:
            tree = ast.parse(txt, filename=str(p))
        except SyntaxError:
            # If this happens, tests should fail elsewhere; still record.
            tree = ast.parse("", filename=str(p))
        mod_doc = ast.get_docstring(tree) or ""
        mod_doc_1 = mod_doc.strip().splitlines()[0] if mod_doc.strip() else ""

        collector = DefCollector()
        collector.visit(tree)

        defs: List[DefRec] = []
        for kind, qual, lineno, node in collector.defs:
            name = qual.split(".")[-1]
            decorators: List[str] = []
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                decorators = [decorator_str(d) for d in node.decorator_list]
            doc = ast.get_docstring(node) or ""
            sig = signature_from_node(node)
            defs.append(DefRec(
                file=rel,
                kind=kind,
                qual=qual,
                name=name,
                lineno=lineno,
                sig=sig,
                decorators=decorators,
                doc=doc.strip(),
            ))

        # Usage classification (best-effort static scan)
        for d in defs:
            if d.kind in ("method", "asyncmethod"):
                if d.name.startswith("__") and d.name.endswith("__"):
                    d.status = "special"
                    continue
                pat = re.compile(r"\." + re.escape(d.name) + r"\b")
                occ_self = len(pat.findall(txt))
                occ_other = count_occurrences(pat, corpus_src, exclude=p)
                occ_tests = count_occurrences(pat, corpus_tests)
                if occ_other > 0 or occ_tests > 0:
                    d.status = "used-static"
                    d.notes = f".name occurrences outside module: {occ_other}, tests: {occ_tests}"
                elif occ_self >= 1:
                    d.status = "used-internal"
                    d.notes = f".name occurrences in module: {occ_self}"
                elif is_framework_used(d.decorators):
                    d.status = "used-framework"
                    d.notes = f"decorators: {', '.join(d.decorators)}"
                else:
                    d.status = "maybe-unused"
                    d.notes = "no .name usage found"
            else:
                pat = re.compile(r"\b" + re.escape(d.name) + r"\b")
                occ_self = len(pat.findall(txt))
                occ_other = count_occurrences(pat, corpus_src, exclude=p)
                occ_tests = count_occurrences(pat, corpus_tests)
                if occ_other > 0 or occ_tests > 0:
                    d.status = "used-static"
                    d.notes = f"name occurrences outside module: {occ_other}, tests: {occ_tests}"
                elif occ_self >= 2:
                    d.status = "used-internal"
                    d.notes = f"name occurrences in module: {occ_self}"
                elif d.kind in ("function", "asyncfunction") and is_framework_used(d.decorators):
                    d.status = "used-framework"
                    d.notes = f"decorators: {', '.join(d.decorators)}"
                else:
                    d.status = "maybe-unused"
                    d.notes = "no name usage found"

        # record index
        index_lines.append(f"- `{mod}` — `{rel}`" + (f" — {mod_doc_1}" if mod_doc_1 else ""))

        # build module inventory
        inv["modules"].append({
            "module": mod,
            "file": rel,
            "doc": mod_doc.strip(),
            "defs": [d.__dict__ for d in defs],
        })

        # black book entries
        for d in defs:
            if d.status == "maybe-unused":
                black.append({
                    "module": mod,
                    "file": rel,
                    "qual": d.qual,
                    "kind": d.kind,
                    "sig": d.sig,
                    "lineno": d.lineno,
                    "doc": d.doc,
                    "notes": d.notes,
                    "decorators": d.decorators,
                    "excerpt": "\n".join(txt.splitlines()[max(0, d.lineno-1):min(len(txt.splitlines()), d.lineno+6)]),
                    "purpose": (d.doc.splitlines()[0].strip() if d.doc else ""),
                })

    # Write JSON inventory
    (DOCS_AUDIT / "src_inventory.json").write_text(json.dumps(inv, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write index
    (DOCS_AUDIT / "src_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    # Write human-readable inventory
    inv_lines: List[str] = [
        "# Source inventory (auto-generated)",
        "",
        "This file is generated from the code under `src/`. It is meant to be *exhaustive* and *truthful*.",
        "",
        "Status legend:",
        "- **used-static**: referenced from other modules / tests",
        "- **used-internal**: referenced within the same module",
        "- **used-framework**: invoked via decorators / registration (Typer, ops registry, Pydantic validators)",
        "- **maybe-unused**: no static usage found (kept; see black book)",
        "- **special**: dunder methods",
        "",
    ]

    # helper: group defs by class
    for modrec in inv["modules"]:
        inv_lines.append(f"## `{modrec['module']}`")
        inv_lines.append(f"**File:** `{modrec['file']}`")
        if modrec["doc"]:
            inv_lines.append("")
            inv_lines.append(modrec["doc"])
        inv_lines.append("")

        defs = modrec["defs"]
        classes = [d for d in defs if d["kind"] == "class"]
        funcs = [d for d in defs if d["kind"] in ("function", "asyncfunction")]
        methods = [d for d in defs if d["kind"] in ("method", "asyncmethod")]

        if funcs:
            inv_lines.append("### Functions")
            inv_lines.append("")
            inv_lines.append("| name | signature | status | notes |")
            inv_lines.append("|---|---|---|---|")
            for d in funcs:
                nm = d["qual"]
                inv_lines.append(f"| `{nm}` | `{d['sig']}` | **{d['status']}** | {d.get('notes','')} |")
            inv_lines.append("")

        if classes:
            inv_lines.append("### Classes")
            inv_lines.append("")
            for c in classes:
                inv_lines.append(f"#### `{c['qual']}` — **{c['status']}**")
                if c.get("doc"):
                    inv_lines.append("")
                    inv_lines.append(c["doc"])
                inv_lines.append("")
                # list methods for this class
                cls = c["qual"].split(".")[0]
                mlist = [m for m in methods if m["qual"].startswith(cls + ".")]
                if mlist:
                    inv_lines.append("| method | signature | status | notes |")
                    inv_lines.append("|---|---|---|---|")
                    for m in mlist:
                        inv_lines.append(f"| `{m['qual']}` | `{m['sig']}` | **{m['status']}** | {m.get('notes','')} |")
                    inv_lines.append("")

    (DOCS_AUDIT / "src_inventory.md").write_text("\n".join(inv_lines) + "\n", encoding="utf-8")

    # Write black book
    black_lines: List[str] = [
        "# Black book: definitions with no static usage (auto-generated)",
        "",
        "This list is *conservative* and based on static scanning. Items here are **not deleted**.",
        "They are flagged for human review (could be future hooks, legacy leftovers, or truly dead code).",
        "",
        f"Total entries: **{len(black)}**",
        "",
        "| module | file:line | symbol | kind | signature | notes |",
        "|---|---|---|---|---|---|",
    ]

    for b in sorted(black, key=lambda x: (x["file"], x["lineno"], x["qual"])):
        loc = f"`{b['file']}:{b['lineno']}`"
        sig = b["sig"] or ""
        notes = b.get("notes", "")
        black_lines.append(
            f"| `{b['module']}` | {loc} | `{b['qual']}` | {b['kind']} | `{sig}` | {notes} |"
        )

    black_lines.append("")
    black_lines.append("## Details")
    black_lines.append("")
    black_lines.append(
        "Each entry below includes a small source excerpt to help review intent without deleting code."
    )
    black_lines.append("")

    for b in sorted(black, key=lambda x: (x["file"], x["lineno"], x["qual"])):
        black_lines.append(f"### `{b['qual']}`")
        black_lines.append(f"- **Module:** `{b['module']}`")
        black_lines.append(f"- **Location:** `{b['file']}:{b['lineno']}`")
        if b.get("purpose"):
            black_lines.append(f"- **Doc first-line:** {b['purpose']}")
        if b.get("decorators"):
            black_lines.append(f"- **Decorators:** {', '.join(b['decorators'])}")
        black_lines.append("")
        if b.get("excerpt"):
            black_lines.append("```text")
            black_lines.append(b["excerpt"])
            black_lines.append("```")
        black_lines.append("")
    (DOCS_AUDIT / "black_book.md").write_text("\n".join(black_lines) + "\n", encoding="utf-8")

    print(f"[doc_inventory] wrote: {DOCS_AUDIT / 'src_index.md'}")
    print(f"[doc_inventory] wrote: {DOCS_AUDIT / 'src_inventory.md'}")
    print(f"[doc_inventory] wrote: {DOCS_AUDIT / 'black_book.md'}")
    print(f"[doc_inventory] wrote: {DOCS_AUDIT / 'src_inventory.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
