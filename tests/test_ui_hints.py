from blockbus.ui.hints import build_ui_hints

def test_ui_hints_structure():
    proj_defaults = {
        "llm": {"default_profile": "main"}
    }
    hints = build_ui_hints(proj_defaults)

    assert hints["schema"] == "ui.hints/v1"
    assert "llm.chat" in hints["ops"]
    chat_hints = hints["ops"]["llm.chat"]
    assert "param_hints" in chat_hints
    assert chat_hints["param_hints"]["system"]["widget"] == "textarea"
    assert "slider" in chat_hints["param_hints"]["temperature"]["widget"]

def test_ui_hints_optional():
    # Verify it doesn't crash with empty defaults
    hints = build_ui_hints({})
    assert hints["schema"] == "ui.hints/v1"
