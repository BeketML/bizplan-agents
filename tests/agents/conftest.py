import asyncio
from unittest.mock import MagicMock

import pytest

from bizplan.agents.runtime.prompts import Prompt
from bizplan.agents.runtime.services import Services
from bizplan.conversations.client import ConversationClient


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
    def create(api, system: str = "system", user: str = "{{history}}|{{message}}", title: str | None = None):
        title_writer = MagicMock()
        title_writer.write.return_value = title
        prompts = MagicMock()
        prompts.get.return_value = Prompt(system, user)
        return Services(
            api=api,
            conversations=ConversationClient(api, 8),
            title_writer=title_writer,
            prompts=prompts,
            model=MagicMock(),
            utility_model=MagicMock(),
        )

    return create


@pytest.fixture
def collect():
    """Read all events of a stream."""

    def collect(stream) -> list:
        async def read():
            return [event async for event in stream]

        return asyncio.run(read())

    return collect
