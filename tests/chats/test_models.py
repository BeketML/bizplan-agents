import pytest

from business_plan_assistant.chats.models import Chat, Message, transcript


@pytest.mark.parametrize(
    ("content", "text"),
    [({"text": "Hi"}, "Hi"), ('{"text": "Hi"}', "Hi"), ("Hi", ""), ("[1]", ""), ({"text": None}, ""), (None, "")],
)
def test_message_text(content, text):
    assert Message.from_record({"content": content}).text == text


def test_transcript_is_oldest_first_without_empty_messages():
    messages = [
        Message.from_record({"is_user": True, "content": {"text": "And the price? "}}),
        Message.from_record({"is_user": False, "content": None}),
        Message.from_record({"is_user": False, "content": {"text": "We sell bread."}}),
    ]
    assert transcript(messages) == ["[AI]\nWe sell bread.\n", "[USER]\nAnd the price?\n"]


@pytest.mark.parametrize(("title", "needs_title"), [(None, True), ("New Chat", True), ("", False), ("Bakery", False)])
def test_only_a_new_chat_needs_a_title(title, needs_title):
    assert Chat.from_record({"chat_title": title}).needs_title is needs_title
