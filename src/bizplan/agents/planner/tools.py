"""The tools that the plan writer uses to fill the plan of one chat."""

import logging

from strands import tool

from bizplan.plans.client import PlanClient
from bizplan.plans.plan import Plan

logger = logging.getLogger(__name__)


class PlanTools:
    def __init__(self, plan: Plan, plans: PlanClient):
        self._plan = plan
        self._plans = plans

    def all(self) -> list:
        return [self.read_section, self.save_answer, self.list_open_questions, self.export_plan]

    @tool(
        name="read_section",
        description="Shows the questions and the answers of one block of the plan",
    )
    def read_section(self, block_id: str) -> str:
        try:
            block = self._plans.block(self._plan.doc_id, block_id)
        except Exception:
            logger.exception("Cannot read block %s of document %s", block_id, self._plan.doc_id)
            return f"Failed to fetch block content for block_id {block_id}."
        if not block.questions:
            return "Block content is empty."
        return "\n".join(f"{item.id}: {dict(question=item.text, answer=item.answer)}" for item in block.questions)

    @tool(
        name="save_answer",
        description="Saves the answer to one question of a block",
    )
    def save_answer(self, block_id: str, question_id: str, answer: str) -> str:
        try:
            self._plans.save_answer(self._plan.doc_id, block_id, question_id, answer)
        except Exception:
            logger.exception("Cannot update block %s of document %s", block_id, self._plan.doc_id)
            return f"Failed to update block content for block_id {block_id}."
        return f"Block content updated successfully for block_id {block_id}."

    @tool(
        name="list_open_questions",
        description="Lists the open questions of the current or the next block. Call it at the end of each turn",
    )
    def list_open_questions(self) -> str:
        try:
            questions = self._plans.next_questions(self._plan.doc_id)
        except Exception:
            logger.exception("Cannot read the next questions of document %s", self._plan.doc_id)
            return "Failed to fetch unanswered questions."
        return "\n".join(questions) if questions else "All questions are answered."

    @tool(
        name="export_plan",
        description="Writes the plan as a document. Call it only when the user asks to see the result",
    )
    def export_plan(self) -> str:
        try:
            self._plan.summarize(self._plan.refresh().complete)
            self._plan.save_document()
        except Exception:
            logger.exception("Cannot generate document %s", self._plan.doc_id)
            return "Failed to generate document"
        return "Document generated and saved"
