"""Business plans, their blocks and questions.

Blocks and documents keep their stored item in `record`. The API returns the record, so a client also gets the
attributes that this code does not know.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class BlockStatus(StrEnum):
    QUEUE = "QUEUE"  # the summary is missing or out of date
    IN_PROCESS = "IN_PROCESS"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    answer: Any

    @property
    def is_answered(self) -> bool:
        return bool(self.answer)


@dataclass(frozen=True)
class Block:
    id: str
    title: str
    questions: tuple[Question, ...]
    status: str
    summary: str
    record: dict[str, Any] = field(repr=False)

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "Block":
        content = record.get("content")
        questions = content if isinstance(content, dict) else {}
        return cls(
            id=str(record["block_id"]),
            title=str(record.get("block_title", "")),
            questions=tuple(
                Question(question_id, str(item.get("question", "")), item.get("answer"))
                for question_id, item in sorted(questions.items())
                if isinstance(item, dict)
            ),
            status=record.get("status") or "",
            summary=record.get("summary") or "",
            record=record,
        )

    @property
    def number(self) -> float:
        """The position in the plan. IDs are numbers such as 5.1, but they are stored as text."""
        match = re.search(r"\d+(\.\d+)?", self.id)
        return float(match[0]) if match else 0.0

    @property
    def is_complete(self) -> bool:
        return bool(self.questions) and all(question.is_answered for question in self.questions)


@dataclass(frozen=True)
class PlanDocument:
    id: str
    chat_id: str
    deleted: bool
    record: dict[str, Any] = field(repr=False)

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "PlanDocument":
        return cls(
            id=record["doc_id"],
            chat_id=record.get("chat_id", ""),
            deleted=bool(record.get("deleted")),
            record=record,
        )
