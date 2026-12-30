import pytest

from business_plan_assistant.platform.settings import AgentSettings, require_env


def test_defaults(monkeypatch):
    monkeypatch.delenv("MODEL_ID")
    settings = AgentSettings.from_env()
    assert settings.model_id == settings.title_model_id == "eu.anthropic.claude-sonnet-4-20250514-v1:0"
    assert (settings.budget_tokens, settings.max_tokens, settings.chat_history_limit) == (2048, 4096, 8)


@pytest.mark.parametrize("value", [None, ""])
def test_missing_variable(monkeypatch, value):
    monkeypatch.delenv("API_BASE_URL")
    if value is not None:
        monkeypatch.setenv("API_BASE_URL", value)
    with pytest.raises(RuntimeError, match="API_BASE_URL"):
        require_env("API_BASE_URL")
