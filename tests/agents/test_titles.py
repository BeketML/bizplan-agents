from bizplan.agents.runtime import titles
from bizplan.agents.runtime.titles import TitleWriter
from bizplan.conversations.client import ConversationClient

CONVERSATION = "/v1/conversations/c1"


def write_title(api) -> str | None:
    return TitleWriter(ConversationClient(api, 8), model=None).write("c1", "How do I open a {bakery}?")


def test_new_conversation_gets_a_title(fake_api, monkeypatch):
    prompts = []

    def generate(model, system_prompt, prompt, output_type):
        prompts.append(prompt)
        return output_type(title="Bakery")

    monkeypatch.setattr(titles, "generate", generate)
    assert write_title(fake_api({CONVERSATION: {"title": None}})) == "Bakery"
    assert "How do I open a {bakery}?" in prompts[0]


def test_existing_title_stays(fake_api, monkeypatch):
    monkeypatch.setattr(titles, "generate", lambda *args: titles.Title(title="Different"))
    assert write_title(fake_api({CONVERSATION: {"title": "Bakery"}})) is None


def test_failure_does_not_stop_the_answer(fake_api):
    assert write_title(fake_api({CONVERSATION: RuntimeError("internal")})) is None
