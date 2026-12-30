import pytest
from pydantic import ValidationError

from bizplan.agents.planner import language as language_module
from bizplan.agents.planner.language import DetectedLanguage, default_language, detect_language


@pytest.mark.parametrize(("detected", "expected"), [("kk", "kk"), ("en", "en"), ("other", "ru")])
def test_detected_language(monkeypatch, detected, expected):
    prompts = []

    def generate(model, system_prompt, prompt, output_type):
        prompts.append(prompt)
        return output_type(language=detected)

    monkeypatch.setattr(language_module, "generate", generate)
    assert detect_language("model", "ә" * 5000, "ru") == expected
    assert prompts[0].count("ә") == 1000


def test_failure_gives_the_default_language(monkeypatch):
    def generate(*args):
        raise RuntimeError("internal")

    monkeypatch.setattr(language_module, "generate", generate)
    assert detect_language("model", "Сәлем", "ru") == "ru"


def test_model_cannot_return_an_unknown_language():
    with pytest.raises(ValidationError):
        DetectedLanguage(language="uk")


def test_default_language_must_be_supported(monkeypatch):
    monkeypatch.setenv("DEFAULT_LANGUAGE", "de")
    with pytest.raises(RuntimeError):
        default_language()
