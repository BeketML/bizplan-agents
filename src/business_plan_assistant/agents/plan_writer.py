"""The plan writer: fills the business plan block by block and generates the document."""

import asyncio
import threading
from collections.abc import AsyncIterator
from typing import Any

import boto3

from business_plan_assistant.agents.language import default_language, detect_language
from business_plan_assistant.agents.model import create_agent
from business_plan_assistant.agents.plan_tools import PlanTools
from business_plan_assistant.agents.prompts import render
from business_plan_assistant.agents.services import Services
from business_plan_assistant.agents.streaming import Request, respond, stream_agent
from business_plan_assistant.plans.client import PlanClient
from business_plan_assistant.plans.document_store import DocumentStore
from business_plan_assistant.plans.plan import Plan
from business_plan_assistant.platform.settings import AgentSettings, require_env


class PlanWriter:
    def __init__(self, services: Services, prompt_id: str, store: DocumentStore, default_language: str):
        self._services = services
        self._prompt_id = prompt_id
        self._store = store
        self._default_language = default_language
        self._plans = PlanClient(services.api)

    @classmethod
    def from_env(cls) -> "PlanWriter":
        settings = AgentSettings.from_env()
        store = DocumentStore(boto3.client("s3", region_name=settings.aws_region), require_env("DOCUMENTS_BUCKET"))
        return cls(Services.create(settings), require_env("BUSINESS_PLAN_PROMPT_ID"), store, default_language())

    async def handle(self, payload: Any) -> AsyncIterator[dict]:
        async for event in respond(payload, self._answer):
            yield event

    async def _answer(self, request: Request) -> AsyncIterator[dict]:
        services = self._services
        language = await asyncio.to_thread(detect_language, services.api, request.query, self._default_language)
        template = await asyncio.to_thread(services.prompts.get, self._prompt_id)
        history = ""
        plan = None
        if request.chat_id:
            history = await asyncio.to_thread(services.chats.history, request.chat_id)
            title = await asyncio.to_thread(services.titles.create, request.chat_id, request.query)
            if title:
                yield {"title": title}
            plan = await asyncio.to_thread(self._open_plan, request.chat_id, language)

        # Without a chat there is no plan, so the agent can only talk.
        tools = PlanTools(plan, self._plans).all() if plan else []
        agent = create_agent(services.model, render(template.system, language=language), tools)
        prompt = render(template.user, language=language, query=request.query, chat_history=history)
        async for event in stream_agent(agent, prompt):
            yield event

        if plan:
            async for event in finish_turn(plan):
                yield event

    def _open_plan(self, chat_id: str, language: str) -> Plan:
        doc_id = self._plans.open(chat_id)
        return Plan(chat_id, doc_id, language, self._plans, self._services.chats, self._store)


async def finish_turn(plan: Plan) -> AsyncIterator[dict]:
    """Update the progress after the answer. Generate the document when the last block is complete."""
    if plan.version:  # the agent called generate_document
        yield document_event(plan)
        return

    state = await asyncio.to_thread(plan.refresh)
    if not state.is_full:
        yield status_event(f"{len(state.complete)} of {state.total} blocks are filled.")
        threading.Thread(target=plan.summarize, args=(state.complete,)).start()
        return

    yield status_event("All blocks are filled.")
    if await asyncio.to_thread(plan.summarize, state.complete):
        yield status_event("Document generation started...")
        await asyncio.to_thread(plan.save_document)
        yield document_event(plan)


def status_event(content: str) -> dict:
    return {"type": "status", "content": content}


def document_event(plan: Plan) -> dict:
    return {
        "type": "document_generated",
        "content": "Document generation completed successfully.",
        "doc_id": plan.doc_id,
        "version": plan.version,
    }
