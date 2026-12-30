"""Lambda with the routes of chats and messages. The handler is `lambda_handler`."""

from typing import Any

from business_plan_assistant.chats.repository import ChatRepository, MessageRepository
from business_plan_assistant.chats.search import search_chats
from business_plan_assistant.platform.dynamodb import open_table
from business_plan_assistant.platform.http_api import create_api, flag, read_body

api = create_api(cors_max_age=3000)
chats = ChatRepository(open_table("CHATS_TABLE"))
messages = MessageRepository(open_table("MESSAGES_TABLE"))


def lambda_handler(event: dict, context: Any) -> dict:
    return api.resolve(event, context)


@api.post("/chats")
def create_chat():
    user_id = read_body(api).get("user_id")
    if not user_id:
        raise ValueError("user_id is required")
    return chats.create(user_id).record


@api.get("/users/<user_id>/chats")
def list_chats(user_id: str):
    return {"chats": [chat.record for chat in chats.of_owner(user_id, flag(api, "include_deleted"))]}


@api.get("/chats/search")
def search():
    user_id = api.current_event.get_query_string_value("user_id")
    keyword = api.current_event.get_query_string_value("keyword")
    if not user_id or not keyword:
        raise ValueError("user_id and keyword are required")
    return {"chats": search_chats(chats, messages, user_id, keyword)}


@api.get("/chats/<chat_id>")
def get_chat(chat_id: str):
    chat = chats.find(chat_id)
    return {"chat_information": chat.record} if chat else _not_found(chat_id)


@api.put("/chats/<chat_id>/title")
def rename_chat(chat_id: str):
    return _set_field(chat_id, "chat_title", read_body(api).get("new_title"))


# The business plan agent sends PATCH. PUT is the older route.
@api.patch("/chats/<chat_id>")
@api.put("/chats/<chat_id>/progress")
def save_progress(chat_id: str):
    return _set_field(chat_id, "doc_progress", read_body(api).get("doc_progress"))


@api.delete("/chats/<chat_id>")
def delete_chat(chat_id: str):
    return _set_field(chat_id, "deleted", True)


@api.post("/chats/<chat_id>/messages")
def add_message(chat_id: str):
    body = read_body(api)
    if any(name not in body for name in ("is_user", "content", "source")):
        raise ValueError("is_user, content and source are required")
    return messages.add(chat_id, body["is_user"], body["content"], body["source"]).record


@api.get("/chats/<chat_id>/messages")
def list_messages(chat_id: str):
    limit = api.current_event.get_query_string_value("limit")
    if limit is not None and (not limit.isdecimal() or int(limit) < 1):
        raise ValueError("limit must be a positive number")
    return {"messages": [message.record for message in messages.of_chat(chat_id, int(limit) if limit else None)]}


def _set_field(chat_id: str, name: str, value: Any):
    if value is None:
        raise ValueError(f"A value for {name} is required")
    if not chats.set_field(chat_id, name, value):
        return _not_found(chat_id)
    return {"message": f"Chat {chat_id} updated"}


def _not_found(chat_id: str):
    return {"error": f"Chat {chat_id} not found"}, 404
