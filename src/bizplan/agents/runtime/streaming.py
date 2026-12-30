"""The request and the event stream, the same for both deployed agents."""

import logging
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

from strands import Agent

from bizplan.agents.runtime.events import Event, ModelChunk, ModelMessage, RequestFailed

logger = logging.getLogger(__name__)

ERROR_MESSAGE = "The request could not be processed. Please try again."


@dataclass(frozen=True)
class Request:
    message: str
    conversation_id: str | None

    @classmethod
    def parse(cls, payload: Any) -> "Request":
        """Raise ValueError with a message for the client if the payload is not valid."""
        if not isinstance(payload, dict):
            raise ValueError("The payload must be a JSON object")

        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            raise ValueError("message must be a text and must not be empty")

        conversation_id = payload.get("conversation_id")
        # The ID becomes a part of the API path, so "../" must not get through.
        if conversation_id is not None and not (
            isinstance(conversation_id, str) and re.fullmatch(r"[\w-]+", conversation_id)
        ):
            raise ValueError("conversation_id is not valid")
        return cls(message, conversation_id)


async def respond(payload: Any, answer: Callable[[Request], AsyncIterator[Event]]) -> AsyncIterator[dict]:
    """Stream the events as JSON objects. The client sees a failure as one error event without internal details."""
    try:
        request = Request.parse(payload)
    except ValueError as error:
        yield RequestFailed(code="invalid_request", message=str(error)).model_dump()
        return

    try:
        async for event in answer(request):
            yield event.model_dump()
    except Exception:
        logger.exception("Request failed")
        yield RequestFailed(code="internal_error", message=ERROR_MESSAGE).model_dump()


async def stream_agent(agent: Agent, prompt: str) -> AsyncIterator[ModelChunk | ModelMessage]:
    """Forward model chunks and complete messages. Other events contain internal agent state."""
    async for event in agent.stream_async(prompt):
        if "event" in event:
            yield ModelChunk(chunk=event["event"])
        elif "message" in event:
            yield ModelMessage(message=event["message"])
