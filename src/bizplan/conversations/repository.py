"""Conversations and messages in DynamoDB."""

import time
import uuid
from collections.abc import Iterator
from dataclasses import asdict
from typing import Any

from boto3.dynamodb.conditions import Key

from bizplan.conversations.models import Conversation, Message
from bizplan.core.dynamodb import query_items, set_fields, timestamp
from bizplan.core.records import read_record


class ConversationRepository:
    def __init__(self, table):
        self._table = table

    def create(self, user_id: str) -> Conversation:
        now = timestamp()
        conversation = Conversation(
            conversation_id=uuid.uuid4().hex,
            user_id=user_id,
            title=None,
            deleted=False,
            created_at=now,
            updated_at=now,
        )
        self._table.put_item(Item=asdict(conversation))
        return conversation

    def find(self, conversation_id: str) -> Conversation | None:
        return _read(self._table.get_item(Key={"conversation_id": conversation_id}).get("Item"))

    def of_user(
        self, user_id: str, include_deleted: bool = False, after: tuple[str, str] | None = None
    ) -> Iterator[Conversation]:
        """Yield the conversations of a user, last updated first. Start after the given `updated_at` and ID."""
        query = {}
        if after:
            updated_at, conversation_id = after
            query["ExclusiveStartKey"] = {
                "user_id": user_id,
                "updated_at": updated_at,
                "conversation_id": conversation_id,
            }
        items = query_items(
            self._table,
            IndexName="by_user",
            KeyConditionExpression=Key("user_id").eq(user_id),
            ScanIndexForward=False,
            **query,
        )
        return (read_record(Conversation, item) for item in items if include_deleted or not item["deleted"])

    def rename(self, conversation_id: str, title: str) -> Conversation | None:
        """Return None if the conversation does not exist."""
        return _read(set_fields(self._table, {"conversation_id": conversation_id}, {"title": title}))

    def delete(self, conversation_id: str) -> bool:
        """Mark the conversation as deleted. Return False if it does not exist."""
        return set_fields(self._table, {"conversation_id": conversation_id}, {"deleted": True}) is not None


class MessageRepository:
    def __init__(self, table):
        self._table = table

    def add(self, conversation_id: str, role: str, text: str, metadata: dict[str, Any]) -> Message:
        message = Message(
            conversation_id=conversation_id,
            message_id=_new_message_id(),
            role=role,
            text=text,
            metadata=metadata,
            created_at=timestamp(),
        )
        self._table.put_item(Item=asdict(message))
        return message

    def of_conversation(self, conversation_id: str, after: str | None = None, **query) -> Iterator[Message]:
        """Yield the messages of a conversation, newest first. Start after the given message ID."""
        if after:
            query["ExclusiveStartKey"] = {"conversation_id": conversation_id, "message_id": after}
        items = query_items(
            self._table,
            KeyConditionExpression=Key("conversation_id").eq(conversation_id),
            ScanIndexForward=False,
            **query,
        )
        return (read_record(Message, item) for item in items)


def _new_message_id() -> str:
    """Return an ID that starts with the time, so the messages of a conversation sort by time."""
    return f"{time.time_ns() // 1000:016x}{uuid.uuid4().hex[:16]}"


def _read(item: dict | None) -> Conversation | None:
    return read_record(Conversation, item) if item else None
