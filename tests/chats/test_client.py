import requests

from business_plan_assistant.chats.client import ChatClient

MESSAGES = "/chats/c1/messages"


def message(text: str, is_user: bool = True) -> dict:
    return {"is_user": is_user, "content": {"text": text}}


def test_history_is_oldest_first(fake_api):
    api = fake_api({MESSAGES: {"messages": [message("And the price?"), message("We sell bread.", False)]}})
    assert ChatClient(api, 8).history("c1") == "[AI]\nWe sell bread.\n\n[USER]\nAnd the price?\n"


def test_history_does_not_exceed_the_limit(fake_api):
    api = fake_api({MESSAGES: {"messages": [message("3"), message("2"), message("1")]}})
    assert ChatClient(api, 2).history("c1") == "[USER]\n2\n\n[USER]\n3\n"


def test_history_is_empty_for_a_new_chat_or_an_error(fake_api):
    assert ChatClient(fake_api({MESSAGES: {"messages": [message("Hi")]}}), 8).history("c1") == ""
    assert ChatClient(fake_api({MESSAGES: requests.ConnectionError()}), 8).history("c1") == ""


def test_progress(fake_api):
    api = fake_api()
    ChatClient(api, 8).save_progress("c1", 50)
    assert api.writes == [("PATCH", "/chats/c1", {"doc_progress": 50})]
