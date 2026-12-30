import requests

from bizplan.conversations.client import ConversationClient

MESSAGES = "/v1/conversations/c1/messages"


def test_history_is_oldest_first(fake_api, message_json):
    messages = [message_json("And the price?"), message_json("We sell bread.", "assistant")]
    history = ConversationClient(fake_api({MESSAGES: {"messages": messages}}), 8).history("c1")
    assert history == "[assistant]\nWe sell bread.\n\n[user]\nAnd the price?\n"


def test_history_uses_the_limit(message_json):
    class Api:
        def call(self, method, path, params):
            assert (method, path, params) == ("GET", MESSAGES, {"limit": 2})
            return {"messages": [message_json("2"), message_json("1")]}

    assert ConversationClient(Api(), 2).history("c1") == "[user]\n1\n\n[user]\n2\n"


def test_history_is_empty_for_a_new_conversation_or_an_error(fake_api, message_json):
    api = fake_api({MESSAGES: {"messages": [message_json("Hi")]}})
    assert ConversationClient(api, 8).history("c1") == ""
    api = fake_api({MESSAGES: requests.ConnectionError()})
    assert ConversationClient(api, 8).history("c1") == ""


def test_title(fake_api):
    api = fake_api({"/v1/conversations/c1": {"title": "Bakery"}})
    assert ConversationClient(api, 8).title("c1") == "Bakery"
