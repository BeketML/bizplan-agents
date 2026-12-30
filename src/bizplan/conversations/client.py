"""Conversations as the agents see them, through the API."""

import logging

import requests

from bizplan.conversations.models import Message, write_history
from bizplan.core.api_client import ApiClient
from bizplan.core.records import read_record

logger = logging.getLogger(__name__)


class ConversationClient:
    def __init__(self, api: ApiClient, history_limit: int):
        self._api = api
        self._history_limit = history_limit

    def title(self, conversation_id: str) -> str | None:
        return self._api.call("GET", f"/v1/conversations/{conversation_id}")["title"]

    def history(self, conversation_id: str) -> str:
        """Return the last messages as text. An empty string means a new conversation or no history."""
        path = f"/v1/conversations/{conversation_id}/messages"
        try:
            messages = self._api.call("GET", path, params={"limit": self._history_limit})["messages"]
        except requests.RequestException:
            logger.exception("Cannot load the history of conversation %s", conversation_id)
            return ""

        if len(messages) < 2:  # only the current message
            return ""
        return write_history(read_record(Message, message) for message in messages)
