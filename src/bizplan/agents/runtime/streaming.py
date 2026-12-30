"""The request and the event stream, the same for both agents."""

import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

from strands import Agent

logger = logging.getLogger(__name__)

ERROR_MESSAGE = "The request could not be processed. Please try again."


@dataclass(frozen=True)
class Request:
    query: str
    chat_id: str | None

    @classmethod
    def parse(cls, payload: Any) -> "Request":
        """Raise ValueError with a message for the client if the payload is not valid."""
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                raise ValueError("Invalid JSON payload") from None
        if not isinstance(payload, dict):
            raise ValueError("Payload must be a dictionary")

        query = payload.get("prompt") or payload.get("query")
        if not query or not isinstance(query, str):
            raise ValueError("No prompt found. Please provide 'prompt' or 'query' key.")

        chat_id = str(payload.get("chat_id") or "")
        # The ID becomes a part of the API path, so "../" must not get through.
        if not re.fullmatch(r"[\w-]*", chat_id):
            raise ValueError("Invalid chat_id")
        return cls(query, chat_id or None)


async def respond(payload: Any, answer: Callable[[Request], AsyncIterator[dict]]) -> AsyncIterator[dict]:
    """Stream the answer to a payload. The client sees each failure as one error event without internal details."""
    try:
        request = Request.parse(payload)
    except ValueError as error:
        yield {"error": str(error)}
        return

    try:
        async for event in answer(request):
            yield event
    except Exception:
        logger.exception("Request failed")
        yield {"error": ERROR_MESSAGE}


async def stream_agent(agent: Agent, prompt: str) -> AsyncIterator[dict]:
    """Forward model chunks and complete messages. Other events contain internal agent state."""
    async for event in agent.stream_async(prompt):
        public = {key: event[key] for key in ("event", "message") if key in event}
        if public:
            yield public
