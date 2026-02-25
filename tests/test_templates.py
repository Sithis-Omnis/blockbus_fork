from pathlib import Path
from blockbus.scaffold import TEMPLATES, apply_template
from blockbus.project import Project

def test_apply_template(tmp_path):
    root = tmp_path / "myproj"
    root.mkdir()
    Project.init(root)

    files = apply_template("chat_agent", root)
    assert "circuits/chat.yaml" in files
    assert "prompts/chat.prompt" in files
    assert (root / "circuits/chat.yaml").exists()
    assert (root / "prompts/chat.prompt").exists()

    content = (root / "circuits/chat.yaml").read_text()
    assert "llm.chat" in content
    assert "memory.search" in content

def test_template_list_logic():
    assert "chat_agent" in TEMPLATES
    assert "reviewer_team" in TEMPLATES
    assert TEMPLATES["chat_agent"].summary != ""

def test_reviewer_team_template(tmp_path):
    root = tmp_path / "teamproj"
    root.mkdir()
    Project.init(root)
    files = apply_template("reviewer_team", root)
    assert "circuits/team.yaml" in files
    content = (root / "circuits/team.yaml").read_text()
    assert "id: writer" in content
    assert "id: reviewer" in content
