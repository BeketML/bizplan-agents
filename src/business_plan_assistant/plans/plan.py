"""The business plan of one chat during one request of the agent."""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from business_plan_assistant.chats.client import ChatClient
from business_plan_assistant.plans.client import PlanClient
from business_plan_assistant.plans.document_store import DocumentStore
from business_plan_assistant.plans.markdown import render_plan
from business_plan_assistant.plans.models import Block, BlockStatus
from business_plan_assistant.plans.rules import progress_percent

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PlanState:
    complete: list[Block]
    total: int

    @property
    def is_full(self) -> bool:
        return self.total > 0 and len(self.complete) == self.total


class Plan:
    def __init__(
        self, chat_id: str, doc_id: str, language: str, plans: PlanClient, chats: ChatClient, store: DocumentStore
    ):
        self.doc_id = doc_id
        self.version = ""  # set when a document is saved in this request
        self._chat_id = chat_id
        self._language = language
        self._plans = plans
        self._chats = chats
        self._store = store

    def refresh(self) -> PlanState:
        """Save the progress in the chat and remove the summaries of incomplete blocks."""
        blocks = self._plans.blocks(self.doc_id)
        for block in blocks:
            if block.summary and not block.is_complete:
                _try(self._plans.clear_summary, self.doc_id, block.id)

        percent = progress_percent(blocks)
        if percent is not None:
            _try(self._chats.save_progress, self._chat_id, percent)
        return PlanState([block for block in blocks if block.is_complete], len(blocks))

    def summarize(self, blocks: list[Block]) -> bool:
        """Summarize the blocks that changed. Return False if there are none."""
        changed = [block for block in blocks if block.status == BlockStatus.QUEUE]
        for block in changed:
            _try(self._plans.summarize, self.doc_id, block.id)
        return bool(changed)

    def save_document(self) -> None:
        blocks = self._plans.blocks(self.doc_id)
        if not blocks:
            raise ValueError(f"Document {self.doc_id} has no blocks")
        self.version = self._store.save(self.doc_id, render_plan(blocks, self._language))
        _try(self._plans.save_version, self.doc_id, self.version)


def _try(action: Callable, *args) -> None:
    """Run a step that must not stop the answer to the user."""
    try:
        action(*args)
    except Exception:
        logger.exception("%s%s failed", action.__name__, args)
