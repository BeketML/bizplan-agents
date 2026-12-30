from bizplan.conversations.models import Message, write_history


def test_history_is_oldest_first(message_json):
    messages = [Message(**message_json("And the price? ")), Message(**message_json("We sell bread.", "assistant"))]
    assert write_history(messages) == "[assistant]\nWe sell bread.\n\n[user]\nAnd the price?\n"
    assert write_history([]) == ""
