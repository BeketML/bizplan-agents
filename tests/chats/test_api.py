import pytest

from business_plan_assistant.chats import api


@pytest.fixture
def call(tables, send):
    return lambda *args, **kwargs: send(api.lambda_handler, *args, **kwargs)


def save_message(tables, number: int, text: str, chat_id: str = "c1"):
    tables["messages"].put_item(
        Item={
            "chat_id": chat_id,
            "message_id": f"m{number}",
            "last_modified_date": number,
            "is_user": True,
            "content": {"text": text},
        }
    )


def test_new_chat(call):
    status, chat = call("POST", "/chats", {"user_id": "u1"})
    assert status == 200
    assert chat["owner_id"] == "u1"
    assert chat["chat_title"] == "New Chat"
    assert chat["deleted"] is False
    assert chat["doc_progress"] == -1
    assert call("POST", "/chats", {}) == (400, {"error": "Invalid request: user_id is required"})


def test_stored_numbers_are_strings_and_unknown_attributes_stay(call, tables):
    tables["chats"].put_item(Item={"owner_id": "u1", "chat_id": "c1", "last_modified_date": 5, "old_attribute": "x"})
    expected = {"owner_id": "u1", "chat_id": "c1", "last_modified_date": "5", "old_attribute": "x"}
    assert call("GET", "/chats/c1") == (200, {"chat_information": expected})
    assert call("GET", "/users/u1/chats") == (200, {"chats": [expected]})


def test_change_and_delete_a_chat(call):
    _, chat = call("POST", "/chats", {"user_id": "u1"})
    path = f"/chats/{chat['chat_id']}"
    updated = (200, {"message": f"Chat {chat['chat_id']} updated"})

    assert call("PUT", f"{path}/title", {"new_title": "Bakery"}) == updated
    assert call("PATCH", path, {"doc_progress": 0}) == updated
    _, body = call("GET", path)
    assert body["chat_information"]["chat_title"] == "Bakery"
    assert body["chat_information"]["doc_progress"] == "0"

    assert call("PUT", f"{path}/progress", {"doc_progress": 12.5}) == updated
    assert call("GET", path)[1]["chat_information"]["doc_progress"] == "12.5"

    assert call("DELETE", path) == updated
    assert call("GET", "/users/u1/chats") == (200, {"chats": []})
    _, body = call("GET", "/users/u1/chats", query={"include_deleted": "true"})
    assert len(body["chats"]) == 1


def test_errors(call):
    not_found = (404, {"error": "Chat c1 not found"})
    assert call("GET", "/chats/c1") == not_found
    assert call("DELETE", "/chats/c1") == not_found
    assert call("PATCH", "/chats/c1", {"doc_progress": 1}) == not_found
    assert call("PUT", "/chats/c1/title", {}) == (400, {"error": "Invalid request: A value for chat_title is required"})
    assert call("POST", "/chats", "not json")[0] == 400
    assert call("POST", "/chats", ["u1"])[0] == 400
    assert call("GET", "/unknown")[0] == 404


def test_client_does_not_see_the_exception(call, monkeypatch):
    monkeypatch.setattr(api, "chats", None)
    assert call("GET", "/chats/c1") == (500, {"error": "An unexpected server error occurred."})


def test_new_message(call):
    message = {"is_user": True, "content": {"text": "Hi", "score": 0.5}, "source": "web"}
    status, saved = call("POST", "/chats/c1/messages", message)
    assert status == 200
    assert saved["content"] == {"text": "Hi", "score": "0.5"}

    _, body = call("GET", "/chats/c1/messages")
    assert [item["message_id"] for item in body["messages"]] == [saved["message_id"]]
    assert call("POST", "/chats/c1/messages", {"content": {}})[0] == 400


def test_messages_are_newest_first_and_use_the_limit(call, tables):
    for number in (1, 2, 3):
        save_message(tables, number, "Hi")
    _, body = call("GET", "/chats/c1/messages", query={"limit": "2"})
    assert [message["message_id"] for message in body["messages"]] == ["m3", "m2"]
    for limit in ("0", "-1", "x", ""):
        assert call("GET", "/chats/c1/messages", query={"limit": limit})[0] == 400


def test_messages_from_more_than_one_page(call, tables):
    for number in (1, 2, 3):  # a page of DynamoDB has a maximum of 1 MB
        save_message(tables, number, "x" * 380_000)
    _, body = call("GET", "/chats/c1/messages")
    assert [message["message_id"] for message in body["messages"]] == ["m3", "m2", "m1"]


def test_search_in_titles_and_messages(call, tables):
    chats = [("title", "Bakery plan"), ("message", "New Chat"), ("other", "Cars"), ("deleted", "Bakery")]
    for number, (chat_id, title) in enumerate(chats):
        tables["chats"].put_item(
            Item={
                "owner_id": "u1",
                "chat_id": chat_id,
                "chat_title": title,
                "last_modified_date": 10 - number,
                "deleted": chat_id == "deleted",
            }
        )
    save_message(tables, 1, "My BAKERY", chat_id="message")

    query = {"user_id": "u1", "keyword": "bakery"}
    assert call("GET", "/chats/search", query=query) == (200, {"chats": ["title", "message"]})
    assert call("GET", "/chats/search", query={"user_id": "u1"})[0] == 400
