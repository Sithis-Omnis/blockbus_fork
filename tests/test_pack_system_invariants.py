import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
from blockbus.packs.identity import PackIndexItem, PackManifest, canonical_key, get_pack_manifest
from blockbus.utils import entrypoint_is_allowed

@pytest.fixture
def mock_idx():
    idx = {
        "my-dist": PackIndexItem(
            dist="my-dist",
            pack_ids=["my-pack"],
            manifests={"my-pack": PackManifest(package="my-dist", version="1.0", capabilities=["net"])},
            entrypoints_by_group={"blockbus.pack": ["my-pack"], "blockbus.ops": ["my-op"]}
        )
    }
    return idx

def test_invariant_identity_resolution(mock_idx):
    # Canonical key should be the dist name
    assert canonical_key("my-dist", mock_idx) == "my-dist"
    # Canonical key should resolve pack_id to dist name
    assert canonical_key("my-pack", mock_idx) == "my-dist"
    # Canonical key should resolve entrypoint name to dist name
    assert canonical_key("my-op", mock_idx) == "my-dist"

def test_invariant_allowlist_matching():
    ep = MagicMock()
    ep.name = "my-pack"
    ep.dist.name = "my-dist"

    # Matching by ep name
    assert entrypoint_is_allowed(ep, ["my-pack"]) is True
    # Matching by dist name
    assert entrypoint_is_allowed(ep, ["my-dist"]) is True
    # Not matching
    assert entrypoint_is_allowed(ep, ["other"]) is False
    # Empty allowlist means everyone is allowed
    assert entrypoint_is_allowed(ep, []) is True

def test_invariant_get_manifest(mock_idx):
    mf = get_pack_manifest("my-dist", index=mock_idx)
    assert mf is not None
    assert mf.package == "my-dist"
    assert mf.version == "1.0"

    # Non-existent dist
    assert get_pack_manifest("other", index=mock_idx) is None

def test_invariant_lockfile_location():
    from blockbus.packs.lock import LOCKFILE
    assert LOCKFILE == ".blockbus/plugins.lock.json"

def test_invariant_registry_precedence():
    from blockbus.packs.registry_local import load_effective_registry
    from blockbus.packs.sources import RegistrySource

    with patch("blockbus.packs.registry_local.load_combined_registry", return_value={"a": "source-a", "b": "source-b"}):
        with patch("blockbus.packs.registry_local.load_registry", return_value={"b": "local-b", "c": "local-c"}):
            merged = load_effective_registry(Path("."))
            assert merged["a"] == "source-a"
            assert merged["b"] == "local-b" # Local overrides
            assert merged["c"] == "local-c"
