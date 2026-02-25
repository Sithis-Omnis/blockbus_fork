import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
from blockbus.packs.identity import PackIndexItem, PackManifest

@pytest.fixture
def mock_idx():
    idx = {
        "my-dist": PackIndexItem(
            dist="my-dist",
            pack_ids=["my-pack"],
            manifests={"my-pack": PackManifest(package="my-dist", version="1.0", capabilities=["net"])},
            entrypoints_by_group={"blockbus.pack": ["my-pack"]}
        )
    }
    return idx

def test_api_packs_list_logic(mock_idx):
    with patch("blockbus.packs.identity.build_pack_index", return_value=mock_idx):
        from blockbus.packs.identity import build_pack_index, get_pack_manifest, canonical_key

        idx = build_pack_index()
        assert "my-dist" in idx
        mf = get_pack_manifest("my-dist", index=idx)
        assert mf.package == "my-dist"

        # Test enabled logic like in dev_api.py
        allow = ["my-pack"]
        allow_mode = True
        allow_dists = {canonical_key(tok, idx) for tok in allow}

        assert "my-dist" in allow_dists

        packs = []
        for dist, item in idx.items():
            enabled = (not allow_mode) or (dist in allow_dists)
            assert enabled is True

def test_api_packs_disabled_logic(mock_idx):
    with patch("blockbus.packs.identity.build_pack_index", return_value=mock_idx):
        from blockbus.packs.identity import build_pack_index, get_pack_manifest, canonical_key
        idx = build_pack_index()

        allow = ["other"]
        allow_mode = True
        allow_dists = {canonical_key(tok, idx) for tok in allow}

        assert "my-dist" not in allow_dists
