from pathlib import Path


def test_src_index_mentions_all_src_py_files():
    root = Path(__file__).resolve().parents[1]
    src = root / "src"
    index = (root / "docs" / "audit" / "src_index.md").read_text(encoding="utf-8")

    src_files = sorted(p.relative_to(root).as_posix() for p in src.rglob("*.py"))
    missing = [f for f in src_files if f not in index]
    assert not missing, f"src_index.md missing {len(missing)} file(s): {missing[:10]}"
