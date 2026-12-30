"""Chats as the agents see them, through the API."""

import logging

import requests

from business_plan_assistant.chats.models import Chat, Message, transcript
from business_plan_assistant.platform.api_client import ApiClient

logger = logging.getLogger(__name__)


class ChatClient:
    def __init__(self, api: ApiClient, history_limit: int):
        self._api = api
        self._history_limit = history_limit

    def get(self, chat_id: str) -> Chat:
        data = self._api.call("GET", f"/chats/{chat_id}")
        return Chat.from_record(data.get("chat_information") or data)

    def history(self, chat_id: str) -> str:
        """Return the last messages as text, oldest first. An empty string means a new chat or no history."""
        try:
            data = self._api.call("GET", f"/chats/{chat_id}/messages", params={"limit": self._history_limit})
        except requests.RequestException:
            logger.exception("Cannot load the history of chat %s", chat_id)
            return ""

        records = data.get("messages") or []
        if len(records) < 2:  # only the current question
            return ""
        return "\n".join(transcript(map(Message.from_record, records[: self._history_limit])))

    def save_progress(self, chat_id: str, percent: int) -> None:
        self._api.call("PATCH", f"/chats/{chat_id}", json={"doc_progress": percent})
