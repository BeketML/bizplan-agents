"""Titles for new conversations, written by a model."""

import logging
from datetime import datetime

from pydantic import BaseModel, Field
from strands.models import Model

from bizplan.agents.runtime.model import generate
from bizplan.conversations.client import ConversationClient

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You write titles for conversations. Find the main topic or intent of the message of the user and express it as a clear title.

Input:
<message>: the current message of the user
<current_time>: the current time

Rules:
1. Use a maximum of 5 words. The title must be short, informative and easy to understand.
2. Write ONLY in the language of the <message> tag.
3. The title must be clear without other context.
4. Replace pronouns and references, such as "it", "this" or "other", with the names of the things that they mean.
5. Be brief and specific.
"""

USER_PROMPT = """
<current_time>
{current_time}
</current_time>
<message>
{message}
</message>
Title:
"""


class Title(BaseModel):
    title: str = Field(description="The title of the conversation")


class TitleWriter:
    def __init__(self, conversations: ConversationClient, model: Model):
        self._conversations = conversations
        self._model = model

    def write(self, conversation_id: str, message: str) -> str | None:
        """Return a title for a conversation that does not have one. A failure here must not stop the answer."""
        try:
            if self._conversations.title(conversation_id) is not None:
                return None
            prompt = USER_PROMPT.format(current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), message=message)
            return generate(self._model, SYSTEM_PROMPT, prompt, Title).title
        except Exception:
            logger.exception("Cannot write a title for conversation %s", conversation_id)
            return None
