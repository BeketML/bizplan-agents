"""Titles for new chats, written by a model."""

import logging
from datetime import datetime

from pydantic import BaseModel, Field
from strands import Agent
from strands.models import Model

from business_plan_assistant.chats.client import ChatClient

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You write titles for chats. Find the main topic or intent of the question of the user and express it as a clear title.

Input:
<question>: the current question of the user
<current_time>: the current time

Rules:
1. Use a maximum of 5 words. The title must be short, informative and easy to understand.
2. Write ONLY in the language of the <question> tag.
3. The title must be clear without other context.
4. Replace pronouns and references, such as "it", "this" or "other", with the names of the things that they mean.
5. Be brief and specific.
"""

USER_PROMPT = """
<current_time>
{current_time}
</current_time>
<question>
{question}
</question>
Title:
"""


class ChatTitle(BaseModel):
    title: str = Field(description="The title of the chat")


class TitleWriter:
    def __init__(self, chats: ChatClient, model: Model):
        self._chats = chats
        self._model = model

    def create(self, chat_id: str, question: str) -> str | None:
        """Return a title for a chat that does not have one. A failure here must not stop the answer."""
        try:
            if not self._chats.get(chat_id).needs_title:
                return None
            agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=None, model=self._model)
            prompt = USER_PROMPT.format(current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), question=question)
            return agent(prompt, structured_output_model=ChatTitle).structured_output.title
        except Exception:
            logger.exception("Cannot create a title for chat %s", chat_id)
            return None
