"""Plans, their sections and questions."""

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from bizplan.core.records import read_record


@dataclass(frozen=True)
class Plan:
    plan_id: str
    conversation_id: str
    title: str
    description: str
    latest_revision: int | None
    deleted: bool
    created_at: str
    updated_at: str


class SectionStatus(StrEnum):
    OPEN = "open"  # a question has no answer
    CHANGED = "changed"  # complete, but there is no summary of the current answers
    SUMMARIZED = "summarized"


@dataclass(frozen=True)
class Question:
    question_id: str
    number: int
    text: str
    answer: str | None


@dataclass(frozen=True)
class Section:
    plan_id: str
    section_id: str
    number: str
    title: str
    questions: tuple[Question, ...]
    summary: str | None
    answers_version: int
    created_at: str
    updated_at: str

    @property
    def is_complete(self) -> bool:
        return bool(self.questions) and all(question.answer for question in self.questions)

    @property
    def status(self) -> SectionStatus:
        if not self.is_complete:
            return SectionStatus.OPEN
        return SectionStatus.SUMMARIZED if self.summary else SectionStatus.CHANGED

    def to_json(self) -> dict[str, Any]:
        return {**asdict(self), "status": self.status}

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Section":
        questions = tuple(read_record(Question, question) for question in data["questions"])
        return read_record(cls, {**data, "questions": questions})
