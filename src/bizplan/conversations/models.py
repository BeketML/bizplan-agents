"""Conversations and messages. The items in DynamoDB and the JSON of the API have the same fields."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


@dataclass(frozen=True)
class Conversation:
    conversation_id: str
    user_id: str
    title: str | None
    deleted: bool
    created_at: str
    updated_at: str


class Role(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class Message:
    conversation_id: str
    message_id: str
    role: str
    text: str
    metadata: dict[str, Any]
    created_at: str


def write_history(newest_first: Iterable[Message]) -> str:
    """Return the messages as one text, oldest first."""
    return "\n".join(f"[{message.role}]\n{message.text.strip()}\n" for message in reversed(list(newest_first)))
