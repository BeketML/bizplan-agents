import asyncio
from unittest.mock import MagicMock

import pytest

from business_plan_assistant.agents.prompts import Prompt
from business_plan_assistant.agents.services import Services
from business_plan_assistant.chats.client import ChatClient


class FakeAgent:
    """Records the prompt and streams the given events."""

    def __init__(self, events):
        self.events = events
        self.prompt = None

    async def stream_async(self, prompt):
        self.prompt = prompt
        for event in self.events:
            yield event


@pytest.fixture
def fake_agent():
    return FakeAgent


@pytest.fixture
def services():
    def create(api, system: str = "system", user: str = "{{chat_history}}|{{query}}", title: str | None = None):
        titles = MagicMock()
        titles.create.return_value = title
        prompts = MagicMock()
        prompts.get.return_value = Prompt(system, user)
        return Services(api=api, chats=ChatClient(api, 8), titles=titles, prompts=prompts, model=MagicMock())

    return create


@pytest.fixture
def collect():
    """Read all events of a stream."""

    def collect(stream) -> list[dict]:
        async def read():
            return [event async for event in stream]

        return asyncio.run(read())

    return collect
