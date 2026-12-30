"""The tools that the planner uses to fill the plan of one conversation."""

import logging

from strands import tool

from bizplan.agents.planner.session import PlanSession
from bizplan.plans.client import PlanClient
from bizplan.plans.rules import next_section

logger = logging.getLogger(__name__)


class PlanTools:
    def __init__(self, session: PlanSession, plans: PlanClient):
        self._session = session
        self._plans = plans

    def all(self) -> list:
        return [self.read_section, self.save_answer, self.list_next_questions, self.create_revision]

    @tool(
        name="read_section",
        description="Shows the questions and the answers of one section of the plan",
    )
    def read_section(self, section_id: str) -> str:
        try:
            section = self._plans.section(self._session.plan_id, section_id)
        except Exception:
            logger.exception("Cannot read section %s of plan %s", section_id, self._session.plan_id)
            return f"Error: cannot read section {section_id}."
        return "\n".join(
            f"{question.question_id}: {question.text}\nAnswer: {question.answer or 'none'}"
            for question in section.questions
        )

    @tool(
        name="save_answer",
        description="Saves the answer to one question of a section",
    )
    def save_answer(self, section_id: str, question_id: str, answer: str) -> str:
        try:
            self._plans.save_answer(self._session.plan_id, section_id, question_id, answer)
        except Exception:
            logger.exception(
                "Cannot save answer %s of section %s of plan %s", question_id, section_id, self._session.plan_id
            )
            return f"Error: the answer to {question_id} of section {section_id} is not saved."
        return f"The answer to {question_id} of section {section_id} is saved."

    @tool(
        name="list_next_questions",
        description="Lists the questions without an answer in the first open section. Call it at the end of each turn",
    )
    def list_next_questions(self) -> str:
        try:
            section = next_section(self._session.sections())
        except Exception:
            logger.exception("Cannot read the next questions of plan %s", self._session.plan_id)
            return "Error: cannot read the next questions."
        if not section:
            return "All questions have answers."
        return "\n".join(
            [
                f"Section {section.section_id}: {section.number}. {section.title}",
                *(f"{question.question_id}: {question.text}" for question in section.questions if not question.answer),
            ]
        )

    @tool(
        name="create_revision",
        description="Writes the plan as a new revision. Call it only when the user asks to see the result",
    )
    def create_revision(self) -> str:
        try:
            self._session.summarize(self._session.sections())
            self._session.create_revision()
        except Exception:
            logger.exception("Cannot create a revision of plan %s", self._session.plan_id)
            return "Error: the revision is not created."
        return f"Revision {self._session.revision} is created."
