from __future__ import annotations

from pathlib import Path

from blockbus.project import Project
from blockbus.ui.catalog_defaults import project_defaults


def test_project_defaults_exposes_profiles_without_secrets(tmp_path: Path):
    p = Project.init(tmp_path / "p", provider="none", model="none")
    proj = Project.load(tmp_path / "p")
    d = project_defaults(proj)

    assert d["llm"]["default_profile"]
    assert isinstance(d["llm"]["profiles"], dict)
    # No raw API keys in payload
    for _name, cfg in d["llm"]["profiles"].items():
        assert "api_key" not in cfg
        assert "api_key_env" in cfg
