from __future__ import annotations

from pathlib import Path

from blockbus.packs.identity import PackIndexItem, canonical_key
from blockbus.packs.lock import load_lock, save_lock, normalize_lock


def test_canonical_key_resolves_pack_id_to_dist():
    idx = {
        "mydist": PackIndexItem(dist="mydist", pack_ids=["mypack"], entrypoints_by_group={"blockbus.pack": ["mypack"]}),
    }
    assert canonical_key("mydist", idx) == "mydist"
    assert canonical_key("mypack", idx) == "mydist"


def test_lock_normalize_is_idempotent(tmp_path: Path):
    root = tmp_path / "p"
    (root / ".blockbus").mkdir(parents=True)
    lock = {"version": 1, "plugins": {"old_key": {"pip": "x"}}}
    save_lock(root, lock)

    out1 = normalize_lock(root, index={})
    out2 = normalize_lock(root, index={})

    assert out1["version"] >= 2
    assert out2["version"] >= 2
    assert "old_key" in (load_lock(root).get("plugins") or {})
