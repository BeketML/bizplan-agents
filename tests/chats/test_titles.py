from types import SimpleNamespace

from bizplan.chats import titles
from bizplan.chats.client import ChatClient
from bizplan.chats.titles import ChatTitle, TitleWriter


def create_title(api) -> str | None:
    return TitleWriter(ChatClient(api, 8), model=None).create("c1", "How do I open a {bakery}?")


def test_new_chat_gets_a_title(fake_api, monkeypatch):
    prompts = []

    def fake_agent(**kwargs):
        def answer(prompt, structured_output_model):
            prompts.append(prompt)
            return SimpleNamespace(structured_output=structured_output_model(title="Bakery"))

        return answer

    monkeypatch.setattr(titles, "Agent", fake_agent)
    assert create_title(fake_api({"/chats/c1": {"chat_information": {"chat_title": "New Chat"}}})) == "Bakery"
    assert "How do I open a {bakery}?" in prompts[0]
    assert ChatTitle.model_fields.keys() == {"title"}


def test_existing_title_stays(fake_api, monkeypatch):
    monkeypatch.setattr(titles, "Agent", None)  # a call would fail
    assert create_title(fake_api({"/chats/c1": {"chat_information": {"chat_title": "Bakery"}}})) is None


def test_failure_does_not_stop_the_answer(fake_api):
    assert create_title(fake_api({"/chats/c1": RuntimeError("internal")})) is None
