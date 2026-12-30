"""The planner: fills the plan section by section and creates its revisions."""

import asyncio
import threading
from collections.abc import AsyncIterator
from typing import Any

import boto3

from bizplan.agents.planner.language import default_language, detect_language
from bizplan.agents.planner.session import PlanSession
from bizplan.agents.planner.summaries import SummaryWriter
from bizplan.agents.planner.tools import PlanTools
from bizplan.agents.runtime.events import ConversationTitle, Event, PlanProgress, RevisionCreated, RevisionStarted
from bizplan.agents.runtime.model import create_agent
from bizplan.agents.runtime.prompts import render
from bizplan.agents.runtime.services import Services
from bizplan.agents.runtime.streaming import Request, respond, stream_agent
from bizplan.core.settings import AgentSettings, require_env
from bizplan.plans.client import PlanClient
from bizplan.plans.revision_store import RevisionStore
from bizplan.plans.rules import progress_percent


class Planner:
    def __init__(self, services: Services, prompt_id: str, revisions: RevisionStore, default_language: str):
        self._services = services
        self._prompt_id = prompt_id
        self._revisions = revisions
        self._default_language = default_language
        self._plans = PlanClient(services.api)
        self._summary_writer = SummaryWriter(services.utility_model)

    @classmethod
    def from_env(cls) -> "Planner":
        settings = AgentSettings.from_env()
        revisions = RevisionStore(boto3.client("s3", region_name=settings.aws_region), require_env("PLANS_BUCKET"))
        return cls(Services.create(settings), require_env("PLANNER_PROMPT_ID"), revisions, default_language())

    async def handle(self, payload: Any) -> AsyncIterator[dict]:
        async for event in respond(payload, self._answer):
            yield event

    async def _answer(self, request: Request) -> AsyncIterator[Event]:
        services = self._services
        language = await asyncio.to_thread(
            detect_language, services.utility_model, request.message, self._default_language
        )
        prompt = await asyncio.to_thread(services.prompts.get, self._prompt_id)
        history = ""
        session = None
        if request.conversation_id:
            history = await asyncio.to_thread(services.conversations.history, request.conversation_id)
            title = await asyncio.to_thread(services.title_writer.write, request.conversation_id, request.message)
            if title:
                yield ConversationTitle(title=title)
            session = await asyncio.to_thread(self._open_session, request.conversation_id, language)

        # Without a conversation there is no plan, so the agent can only talk.
        tools = PlanTools(session, self._plans).all() if session else []
        agent = create_agent(services.model, render(prompt.system, language=language), tools)
        user_prompt = render(prompt.user, language=language, message=request.message, history=history)
        async for event in stream_agent(agent, user_prompt):
            yield event

        if session:
            async for event in finish_turn(session):
                yield event

    def _open_session(self, conversation_id: str, language: str) -> PlanSession:
        plan_id = self._plans.open(conversation_id)
        return PlanSession(plan_id, language, self._plans, self._summary_writer, self._revisions)


async def finish_turn(session: PlanSession) -> AsyncIterator[Event]:
    """Send the progress after the answer. Create a revision when the last section is complete."""
    if session.revision:  # the agent called create_revision
        yield RevisionCreated(plan_id=session.plan_id, revision=session.revision)
        return

    sections = await asyncio.to_thread(session.sections)
    complete = sum(section.is_complete for section in sections)
    yield PlanProgress(
        plan_id=session.plan_id,
        complete_sections=complete,
        total_sections=len(sections),
        progress_percent=progress_percent(sections),
    )
    if complete < len(sections):
        threading.Thread(target=session.summarize, args=(sections,)).start()
        return

    if await asyncio.to_thread(session.summarize, sections):
        yield RevisionStarted(plan_id=session.plan_id)
        await asyncio.to_thread(session.create_revision)
        yield RevisionCreated(plan_id=session.plan_id, revision=session.revision)
