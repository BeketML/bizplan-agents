import pytest

from bizplan.conversations import api


@pytest.fixture
def call(tables, send):
    return lambda *args, **kwargs: send(api.lambda_handler, *args, **kwargs)


@pytest.fixture
def save_conversation(tables):
    def save(conversation_id: str, title: str | None = None, minute: int = 0, deleted: bool = False) -> None:
        tables["conversations"].put_item(
            Item={
                "conversation_id": conversation_id,
                "user_id": "u1",
                "title": title,
                "deleted": deleted,
                "created_at": "2027-03-01T09:00:00.000Z",
                "updated_at": f"2027-03-01T10:{minute:02}:00.000Z",
            }
        )

    return save


def error(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def ids(body: dict) -> list[str]:
    return [conversation["conversation_id"] for conversation in body["conversations"]]


def test_new_conversation(call):
    status, conversation = call("POST", "/v1/conversations", {"user_id": "u1"})
    assert status == 201
    assert conversation.keys() == {"conversation_id", "user_id", "title", "deleted", "created_at", "updated_at"}
    assert (conversation["user_id"], conversation["title"], conversation["deleted"]) == ("u1", None, False)
    assert call("GET", f"/v1/conversations/{conversation['conversation_id']}") == (200, conversation)
    assert call("POST", "/v1/conversations", {}) == (400, error("invalid_request", "user_id must be a text"))


def test_change_and_delete_a_conversation(call):
    _, conversation = call("POST", "/v1/conversations", {"user_id": "u1"})
    path = f"/v1/conversations/{conversation['conversation_id']}"

    status, renamed = call("PATCH", path, {"title": "Bakery"})
    assert (status, renamed["title"]) == (200, "Bakery")
    assert call("GET", path) == (200, renamed)

    assert call("DELETE", path) == (204, None)
    assert call("GET", path)[1]["deleted"] is True
    query = {"user_id": "u1"}
    assert call("GET", "/v1/conversations", query=query) == (200, {"conversations": [], "next_cursor": None})
    _, body = call("GET", "/v1/conversations", query={**query, "include_deleted": "true"})
    assert ids(body) == [conversation["conversation_id"]]


def test_conversations_are_last_updated_first_in_pages(call, save_conversation):
    for minute, conversation_id in enumerate(["c1", "c2", "c3", "c4"]):
        save_conversation(conversation_id, minute=minute, deleted=conversation_id == "c3")

    query = {"user_id": "u1", "limit": "2"}
    _, first = call("GET", "/v1/conversations", query=query)
    assert ids(first) == ["c4", "c2"]
    _, second = call("GET", "/v1/conversations", query={**query, "cursor": first["next_cursor"]})
    assert (ids(second), second["next_cursor"]) == (["c1"], None)
    assert call("GET", "/v1/conversations", query={"user_id": "u1", "cursor": "x"})[0] == 400
    assert call("GET", "/v1/conversations")[0] == 400


def test_errors(call):
    not_found = (404, error("not_found", "Conversation c1 not found"))
    assert call("GET", "/v1/conversations/c1") == not_found
    assert call("DELETE", "/v1/conversations/c1") == not_found
    assert call("PATCH", "/v1/conversations/c1", {"title": "Bakery"}) == not_found
    assert call("GET", "/v1/conversations/c1/messages") == not_found
    assert call("POST", "/v1/conversations/c1/messages", {"role": "user", "text": "Hi"}) == not_found
    empty_title = (400, error("invalid_request", "title must not be empty"))
    assert call("PATCH", "/v1/conversations/c1", {"title": " "}) == empty_title
    not_json = (400, error("invalid_request", "The body is not valid JSON"))
    assert call("POST", "/v1/conversations", "not json") == not_json
    assert call("POST", "/v1/conversations", ["u1"])[0] == 400
    assert call("GET", "/unknown") == (404, error("not_found", "Not found"))


def test_client_does_not_see_the_exception(call, monkeypatch):
    monkeypatch.setattr(api, "conversations", None)
    expected = (500, error("internal_error", "An unexpected server error occurred."))
    assert call("GET", "/v1/conversations/c1") == expected


def test_new_message(call, save_conversation):
    save_conversation("c1")
    path = "/v1/conversations/c1/messages"
    message = {"role": "user", "text": "Hi", "metadata": {"channel": "web", "score": 0.5, "count": 2}}
    status, saved = call("POST", path, message)
    assert status == 201
    assert {name: saved[name] for name in message} == message
    assert saved["conversation_id"] == "c1"
    assert call("GET", path) == (200, {"messages": [saved], "next_cursor": None})

    _, reply = call("POST", path, {"role": "assistant", "text": "Hello"})
    assert reply["metadata"] == {}
    assert [item["text"] for item in call("GET", path)[1]["messages"]] == ["Hello", "Hi"]


@pytest.mark.parametrize(
    "body",
    [
        {"text": "Hi"},
        {"role": "system", "text": "Hi"},
        {"role": "user"},
        {"role": "user", "text": ""},
        {"role": "user", "text": {"text": "Hi"}},
        {"role": "user", "text": "Hi", "metadata": "web"},
    ],
)
def test_invalid_message(call, save_conversation, body):
    save_conversation("c1")
    assert call("POST", "/v1/conversations/c1/messages", body)[0] == 400


def test_messages_are_newest_first_in_pages(call, tables, save_conversation, message_json):
    save_conversation("c1")
    for message_id in ("m1", "m2", "m3"):
        tables["messages"].put_item(Item=message_json("Hi", message_id=message_id))
    path = "/v1/conversations/c1/messages"

    _, first = call("GET", path, query={"limit": "2"})
    assert [message["message_id"] for message in first["messages"]] == ["m3", "m2"]
    _, second = call("GET", path, query={"limit": "2", "cursor": first["next_cursor"]})
    assert [message["message_id"] for message in second["messages"]] == ["m1"]
    assert second["next_cursor"] is None

    for limit in ("0", "-1", "101", "x", ""):
        assert call("GET", path, query={"limit": limit})[0] == 400


def test_messages_from_more_than_one_page_of_the_table(call, tables, save_conversation, message_json):
    save_conversation("c1")
    for message_id in ("m1", "m2", "m3"):  # a page of DynamoDB has a maximum of 1 MB
        tables["messages"].put_item(Item=message_json("x" * 380_000, message_id=message_id))
    _, body = call("GET", "/v1/conversations/c1/messages")
    assert [message["message_id"] for message in body["messages"]] == ["m3", "m2", "m1"]


def test_search_in_titles_and_messages(call, tables, save_conversation, message_json):
    save_conversation("title", "Bakery plan", minute=4)
    save_conversation("message", None, minute=3)
    save_conversation("other", "Cars", minute=2)
    save_conversation("deleted", "Bakery", minute=1, deleted=True)
    tables["messages"].put_item(Item=message_json("My BAKERY", conversation_id="message"))

    query = {"user_id": "u1", "search": "bakery"}
    _, body = call("GET", "/v1/conversations", query=query)
    assert (ids(body), body["next_cursor"]) == (["title", "message"], None)

    _, first = call("GET", "/v1/conversations", query={**query, "limit": "1"})
    _, second = call("GET", "/v1/conversations", query={**query, "limit": "1", "cursor": first["next_cursor"]})
    assert (ids(first), ids(second)) == (["title"], ["message"])
