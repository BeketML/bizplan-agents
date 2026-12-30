"""Chats and messages.

Each model keeps its stored item in `record`. The API returns the record, so a client also gets the attributes
that this code does not know.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

NEW_CHAT_TITLE = "New Chat"


@dataclass(frozen=True)
class Chat:
    id: str
    owner_id: str
    title: str | None
    deleted: bool
    record: dict[str, Any] = field(repr=False)

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "Chat":
        title = record.get("chat_title")
        return cls(
            id=record.get("chat_id", ""),
            owner_id=record.get("owner_id", ""),
            title=None if title is None else str(title),
            deleted=bool(record.get("deleted")),
            record=record,
        )

    @property
    def needs_title(self) -> bool:
        return self.title in (None, NEW_CHAT_TITLE)


@dataclass(frozen=True)
class Message:
    is_user: bool
    text: str
    record: dict[str, Any] = field(repr=False)

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "Message":
        return cls(is_user=bool(record.get("is_user")), text=_text(record.get("content")), record=record)


def _text(content: Any) -> str:
    """Return the text of a message. The content is an object, or an object that is saved as a JSON string."""
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            return ""
    return str(content.get("text") or "") if isinstance(content, dict) else ""


def transcript(newest_first: Iterable[Message]) -> list[str]:
    """Return one entry for each message with text, oldest first."""
    messages = reversed(list(newest_first))
    return [
        f"[{'USER' if message.is_user else 'AI'}]\n{message.text.strip()}\n" for message in messages if message.text
    ]
