import pytest

from business_plan_assistant.agents.language import default_language, detect_language

ROUTE = "/messages/language"


@pytest.mark.parametrize(
    ("response", "expected"),
    [({"language_code": "kk"}, "kk"), ({"language_code": "uk"}, "ru"), ({}, "ru"), (TimeoutError(), "ru")],
)
def test_language_fallback(fake_api, response, expected):
    assert detect_language(fake_api({ROUTE: response}), "Сәлем", "ru") == expected


def test_long_message_fits_in_a_url():
    class Api:
        def call(self, method, path, params):
            assert len(params["query"]) == 1000
            return {"language_code": "kk"}

    assert detect_language(Api(), "ә" * 5000, "ru") == "kk"


def test_default_language_must_be_supported(monkeypatch):
    monkeypatch.setenv("DEFAULT_LANGUAGE", "de")
    with pytest.raises(RuntimeError):
        default_language()
