"""Lambda with the routes of conversations and messages. The handler is `lambda_handler`."""

from dataclasses import asdict
from typing import Any

from aws_lambda_powertools.event_handler.exceptions import BadRequestError, NotFoundError

from bizplan.conversations.models import Conversation, Role
from bizplan.conversations.repository import ConversationRepository, MessageRepository
from bizplan.conversations.search import search_conversations
from bizplan.core.dynamodb import open_table, take_page
from bizplan.core.http_api import create_api, no_content, read_body, read_flag, read_limit, read_text

api = create_api()
conversations = ConversationRepository(open_table("CONVERSATIONS_TABLE"))
messages = MessageRepository(open_table("MESSAGES_TABLE"))


def lambda_handler(event: dict, context: Any) -> dict:
    return api.resolve(event, context)


@api.post("/v1/conversations")
def create_conversation():
    return asdict(conversations.create(read_text(read_body(api), "user_id"))), 201


@api.get("/v1/conversations")
def list_conversations():
    user_id = api.current_event.get_query_string_value("user_id")
    if not user_id:
        raise BadRequestError("user_id is required")
    limit = read_limit(api)
    found = conversations.of_user(user_id, read_flag(api, "include_deleted"), _read_conversation_cursor())
    search = api.current_event.get_query_string_value("search")
    if search:
        found = iter(search_conversations(found, messages, search))
    page, next_cursor = take_page(found, limit, _conversation_cursor)
    return {"conversations": [asdict(conversation) for conversation in page], "next_cursor": next_cursor}


@api.get("/v1/conversations/<conversation_id>")
def get_conversation(conversation_id: str):
    return asdict(_find(conversation_id))


@api.patch("/v1/conversations/<conversation_id>")
def update_conversation(conversation_id: str):
    conversation = conversations.rename(conversation_id, read_text(read_body(api), "title"))
    if not conversation:
        raise _not_found(conversation_id)
    return asdict(conversation)


@api.delete("/v1/conversations/<conversation_id>")
def delete_conversation(conversation_id: str):
    if not conversations.delete(conversation_id):
        raise _not_found(conversation_id)
    return no_content()


@api.post("/v1/conversations/<conversation_id>/messages")
def add_message(conversation_id: str):
    body = read_body(api)
    role = read_text(body, "role")
    if role not in list(Role):
        raise BadRequestError(f"role must be one of {', '.join(Role)}")
    text = read_text(body, "text")
    metadata = body.get("metadata", {})
    if not isinstance(metadata, dict):
        raise BadRequestError("metadata must be a JSON object")
    _find(conversation_id)
    return asdict(messages.add(conversation_id, role, text, metadata)), 201


@api.get("/v1/conversations/<conversation_id>/messages")
def list_messages(conversation_id: str):
    limit = read_limit(api)
    _find(conversation_id)
    cursor = api.current_event.get_query_string_value("cursor")
    found = messages.of_conversation(conversation_id, cursor, Limit=limit + 1)
    page, next_cursor = take_page(found, limit, lambda message: message.message_id)
    return {"messages": [asdict(message) for message in page], "next_cursor": next_cursor}


def _conversation_cursor(conversation: Conversation) -> str:
    return f"{conversation.updated_at}~{conversation.conversation_id}"


def _read_conversation_cursor() -> tuple[str, str] | None:
    cursor = api.current_event.get_query_string_value("cursor")
    if not cursor:
        return None
    updated_at, _, conversation_id = cursor.partition("~")
    if not updated_at or not conversation_id:
        raise BadRequestError("cursor is not valid")
    return updated_at, conversation_id


def _find(conversation_id: str) -> Conversation:
    conversation = conversations.find(conversation_id)
    if not conversation:
        raise _not_found(conversation_id)
    return conversation


def _not_found(conversation_id: str) -> NotFoundError:
    return NotFoundError(f"Conversation {conversation_id} not found")
