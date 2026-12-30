"""The tools that the plan writer uses to fill the plan of one chat."""

import logging

from strands import tool

from business_plan_assistant.plans.client import PlanClient
from business_plan_assistant.plans.plan import Plan

logger = logging.getLogger(__name__)


class PlanTools:
    def __init__(self, plan: Plan, plans: PlanClient):
        self._plan = plan
        self._plans = plans

    def all(self) -> list:
        return [self.get_block_content, self.update_block_content, self.get_next_questions, self.generate_document]

    @tool(
        name="get_block_content",
        description="Gets the content of a specific block by its ID. Use this tool to explore block content",
    )
    def get_block_content(self, block_id: str) -> str:
        try:
            block = self._plans.block(self._plan.doc_id, block_id)
        except Exception:
            logger.exception("Cannot read block %s of document %s", block_id, self._plan.doc_id)
            return f"Failed to fetch block content for block_id {block_id}."
        if not block.questions:
            return "Block content is empty."
        return "\n".join(f"{item.id}: {dict(question=item.text, answer=item.answer)}" for item in block.questions)

    @tool(
        name="update_block_content",
        description="Fills the answer of a question in a specific block",
    )
    def update_block_content(self, block_id: str, question_id: str, answer: str) -> str:
        try:
            self._plans.save_answer(self._plan.doc_id, block_id, question_id, answer)
        except Exception:
            logger.exception("Cannot update block %s of document %s", block_id, self._plan.doc_id)
            return f"Failed to update block content for block_id {block_id}."
        return f"Block content updated successfully for block_id {block_id}."

    @tool(
        name="get_next_questions",
        description="Gets the list of unanswered questions from the current or the next block. "
        "Always call this tool in the end",
    )
    def get_next_questions(self) -> str:
        try:
            questions = self._plans.next_questions(self._plan.doc_id)
        except Exception:
            logger.exception("Cannot read the next questions of document %s", self._plan.doc_id)
            return "Failed to fetch unanswered questions."
        return "\n".join(questions) if questions else "All questions are answered."

    @tool(
        name="generate_document",
        description="Generates document based on filled blocks. Call when user asks to see the results",
    )
    def generate_document(self) -> str:
        try:
            self._plan.summarize(self._plan.refresh().complete)
            self._plan.save_document()
        except Exception:
            logger.exception("Cannot generate document %s", self._plan.doc_id)
            return "Failed to generate document"
        return "Document generated and saved"
