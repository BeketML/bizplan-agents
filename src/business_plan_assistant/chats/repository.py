"""Chats and messages in DynamoDB."""

import uuid
from collections.abc import Iterator
from typing import Any

from boto3.dynamodb.conditions import Key

from business_plan_assistant.chats.models import NEW_CHAT_TITLE, Chat, Message
from business_plan_assistant.platform.dynamodb import query_items, set_fields, timestamp

BY_DATE = "last_modified_date-index"


class ChatRepository:
    def __init__(self, table):
        self._table = table

    def create(self, owner_id: str) -> Chat:
        now = timestamp()
        record = {
            "chat_id": uuid.uuid4().hex,
            "owner_id": owner_id,
            "chat_title": NEW_CHAT_TITLE,
            "created_date": now,
            "last_modified_date": now,
            "deleted": False,
            "doc_progress": -1,
        }
        self._table.put_item(Item=record)
        return Chat.from_record(record)

    def find(self, chat_id: str) -> Chat | None:
        items = query_items(self._table, IndexName="chat_id-index", KeyConditionExpression=Key("chat_id").eq(chat_id))
        record = next(items, None)
        return Chat.from_record(record) if record else None

    def of_owner(self, owner_id: str, include_deleted: bool = False) -> list[Chat]:
        """Return the chats of a user, newest first."""
        items = query_items(
            self._table,
            IndexName=BY_DATE,
            KeyConditionExpression=Key("owner_id").eq(owner_id),
            ScanIndexForward=False,
        )
        chats = map(Chat.from_record, items)
        return [chat for chat in chats if include_deleted or not chat.deleted]

    def set_field(self, chat_id: str, name: str, value: Any) -> bool:
        """Return False if the chat does not exist."""
        chat = self.find(chat_id)
        if not chat:
            return False
        return set_fields(self._table, {"owner_id": chat.owner_id, "chat_id": chat_id}, {name: value})


class MessageRepository:
    def __init__(self, table):
        self._table = table

    def add(self, chat_id: str, is_user: bool, content: Any, source: str) -> Message:
        now = timestamp()
        record = {
            "message_id": uuid.uuid4().hex,
            "chat_id": chat_id,
            "created_date": now,
            "last_modified_date": now,
            "is_user": is_user,
            "content": content,
            "source": source,
        }
        self._table.put_item(Item=record)
        return Message.from_record(record)

    def of_chat(self, chat_id: str, limit: int | None = None) -> Iterator[Message]:
        """Yield the messages of a chat, newest first."""
        items = query_items(
            self._table,
            limit,
            IndexName=BY_DATE,
            KeyConditionExpression=Key("chat_id").eq(chat_id),
            ScanIndexForward=False,
        )
        return map(Message.from_record, items)
