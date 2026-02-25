from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from blockbus.packs.sources import RegistrySource, refresh_source
from blockbus.packs.install import install_pack


def test_remote_registry_disabled_by_default():
    with TemporaryDirectory() as td:
        root = Path(td)
        src = RegistrySource(source_id="s1", uri="https://example.com/registry.json")
        data, status = refresh_source(root, src, force=True)
        assert data is None
        assert status.startswith("remote-disabled")


def test_remote_registry_host_allowlist_blocks_without_network():
    with TemporaryDirectory() as td:
        root = Path(td)
        (root / "blockbus.toml").write_text(
            """[plugins]\nallow_remote_registry = true\nallow_remote_registry_hosts = [\"allowed.com\"]\n""",
            encoding="utf-8",
        )
        src = RegistrySource(source_id="s2", uri="https://example.com/registry.json")
        data, status = refresh_source(root, src, force=True)
        assert data is None
        assert status.startswith("remote-host-denied")


def test_install_pack_blocks_vcs_by_default_even_dry_run():
    with TemporaryDirectory() as td:
        root = Path(td)
        res = install_pack(root, "git+https://example.com/repo.git", dry_run=True, yes=True)
        assert not res.ok
        assert "allow_pip_vcs" in (res.note or "")
