"""The orchestrator: answers questions about the company and shows the way to the business plan mode."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import boto3

from business_plan_assistant.agents.consultant import Consultant
from business_plan_assistant.agents.model import create_agent
from business_plan_assistant.agents.navigation import open_business_plan_mode
from business_plan_assistant.agents.prompts import render
from business_plan_assistant.agents.services import Services
from business_plan_assistant.agents.streaming import Request, respond, stream_agent
from business_plan_assistant.knowledge.search import KnowledgeBase
from business_plan_assistant.platform.settings import AgentSettings, require_env


class Orchestrator:
    def __init__(self, services: Services, prompt_id: str, consultant: Consultant):
        self._services = services
        self._prompt_id = prompt_id
        self._consultant = consultant

    @classmethod
    def from_env(cls) -> "Orchestrator":
        settings = AgentSettings.from_env()
        services = Services.create(settings)
        search_client = boto3.client("bedrock-agent-runtime", region_name=settings.aws_region)
        consultant = Consultant(
            services.model,
            services.prompts,
            require_env("CONSULTANT_PROMPT_ID"),
            KnowledgeBase(search_client, require_env("KNOWLEDGE_BASE_ID")),
        )
        return cls(services, require_env("ORCHESTRATOR_PROMPT_ID"), consultant)

    async def handle(self, payload: Any) -> AsyncIterator[dict]:
        async for event in respond(payload, self._answer):
            yield event

    async def _answer(self, request: Request) -> AsyncIterator[dict]:
        services = self._services
        template = await asyncio.to_thread(services.prompts.get, self._prompt_id)
        history = ""
        if request.chat_id:
            history = await asyncio.to_thread(services.chats.history, request.chat_id)
            title = await asyncio.to_thread(services.titles.create, request.chat_id, request.query)
            if title:
                yield {"title": title}

        agent = create_agent(services.model, template.system, [self._consultant.answer, open_business_plan_mode])
        prompt = render(template.user, query=request.query, chat_history=history)
        async for event in stream_agent(agent, prompt):
            yield event
