"""The advisor: answers questions about the company and shows the way to the plan mode."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import boto3

from bizplan.agents.advisor.plan_mode import explain_plan_mode
from bizplan.agents.advisor.researcher import Researcher
from bizplan.agents.runtime.events import ConversationTitle, Event
from bizplan.agents.runtime.model import create_agent
from bizplan.agents.runtime.prompts import render
from bizplan.agents.runtime.services import Services
from bizplan.agents.runtime.streaming import Request, respond, stream_agent
from bizplan.core.settings import AgentSettings, require_env
from bizplan.passages.knowledge_base import KnowledgeBase


class Advisor:
    def __init__(self, services: Services, prompt_id: str, researcher: Researcher):
        self._services = services
        self._prompt_id = prompt_id
        self._researcher = researcher

    @classmethod
    def from_env(cls) -> "Advisor":
        settings = AgentSettings.from_env()
        services = Services.create(settings)
        bedrock_agent_runtime = boto3.client("bedrock-agent-runtime", region_name=settings.aws_region)
        researcher = Researcher(
            services.model,
            services.prompts,
            require_env("RESEARCHER_PROMPT_ID"),
            KnowledgeBase(bedrock_agent_runtime, require_env("KNOWLEDGE_BASE_ID")),
        )
        return cls(services, require_env("ADVISOR_PROMPT_ID"), researcher)

    async def handle(self, payload: Any) -> AsyncIterator[dict]:
        async for event in respond(payload, self._answer):
            yield event

    async def _answer(self, request: Request) -> AsyncIterator[Event]:
        services = self._services
        prompt = await asyncio.to_thread(services.prompts.get, self._prompt_id)
        history = ""
        if request.conversation_id:
            history = await asyncio.to_thread(services.conversations.history, request.conversation_id)
            title = await asyncio.to_thread(services.title_writer.write, request.conversation_id, request.message)
            if title:
                yield ConversationTitle(title=title)

        agent = create_agent(services.model, prompt.system, [self._researcher.answer, explain_plan_mode])
        async for event in stream_agent(agent, render(prompt.user, message=request.message, history=history)):
            yield event
