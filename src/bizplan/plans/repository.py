"""Plans and their sections in DynamoDB."""

import uuid
from collections.abc import Iterable
from dataclasses import asdict
from typing import Any

from boto3.dynamodb.conditions import Key

from bizplan.core.dynamodb import query_items, set_fields, timestamp, update_item
from bizplan.core.records import read_record
from bizplan.plans.models import Plan, Question, Section
from bizplan.plans.rules import in_plan_order


class SectionRepository:
    """A section ID, such as market_analysis, is the same in each plan. Thus, each method also needs the plan ID."""

    def __init__(self, table):
        self._table = table

    def create_all(self, plan_id: str, template: Iterable[dict[str, Any]]) -> list[Section]:
        now = timestamp()
        items = [
            {
                "plan_id": plan_id,
                "section_id": section["section_id"],
                "number": section["number"],
                "title": section["title"],
                "questions": {
                    question["question_id"]: {"number": number, "text": question["text"], "answer": None}
                    for number, question in enumerate(section["questions"], 1)
                },
                "summary": None,
                "answers_version": 0,
                "created_at": now,
                "updated_at": now,
            }
            for section in template
        ]
        with self._table.batch_writer() as batch:
            for item in items:
                batch.put_item(Item=item)
        return [_read_section(item) for item in items]

    def of_plan(self, plan_id: str) -> list[Section]:
        """Return the sections in the order of the plan."""
        # The planner reads the sections immediately after it saves an answer, so an old copy is not enough.
        items = query_items(self._table, KeyConditionExpression=Key("plan_id").eq(plan_id), ConsistentRead=True)
        return in_plan_order(map(_read_section, items))

    def find(self, plan_id: str, section_id: str) -> Section | None:
        item = self._table.get_item(Key=_key(plan_id, section_id), ConsistentRead=True).get("Item")
        return _read_section(item) if item else None

    def save_answers(self, plan_id: str, section_id: str, answers: dict[str, str | None]) -> Section | None:
        """Save answers by question ID. This removes the summary, because it is out of date.

        Return None if the section or a question does not exist.
        """
        questions = {f"#question{number}": question_id for number, question_id in enumerate(answers)}
        values = {f":answer{number}": answer for number, answer in enumerate(answers.values())}
        changes = [f"#questions.{name}.#answer = {value}" for name, value in zip(questions, values, strict=True)]
        item = update_item(
            self._table,
            Key=_key(plan_id, section_id),
            UpdateExpression=f"SET {', '.join(changes)}, #summary = :no_summary, "
            "#answers_version = #answers_version + :one, #updated_at = :updated_at",
            ConditionExpression=" AND ".join(f"attribute_exists(#questions.{name})" for name in questions),
            ExpressionAttributeNames={
                **questions,
                "#questions": "questions",
                "#answer": "answer",
                "#summary": "summary",
                "#answers_version": "answers_version",
                "#updated_at": "updated_at",
            },
            ExpressionAttributeValues={**values, ":no_summary": None, ":one": 1, ":updated_at": timestamp()},
        )
        return _read_section(item) if item else None

    def save_summary(self, plan_id: str, section_id: str, summary: str, answers_version: int) -> Section | None:
        """Return None if the answers changed after the given version, because the summary does not describe them."""
        item = update_item(
            self._table,
            Key=_key(plan_id, section_id),
            UpdateExpression="SET #summary = :summary, #updated_at = :updated_at",
            ConditionExpression="#answers_version = :answers_version",
            ExpressionAttributeNames={
                "#summary": "summary",
                "#updated_at": "updated_at",
                "#answers_version": "answers_version",
            },
            ExpressionAttributeValues={
                ":summary": summary,
                ":updated_at": timestamp(),
                ":answers_version": answers_version,
            },
        )
        return _read_section(item) if item else None


class PlanRepository:
    def __init__(self, table):
        self._table = table

    def add(self, plan_id: str, conversation_id: str, title: str, description: str) -> Plan:
        now = timestamp()
        plan = Plan(
            plan_id=plan_id,
            conversation_id=conversation_id,
            title=title,
            description=description,
            latest_revision=None,
            deleted=False,
            created_at=now,
            updated_at=now,
        )
        self._table.put_item(Item=asdict(plan))
        return plan

    def find(self, plan_id: str) -> Plan | None:
        return _read_plan(self._table.get_item(Key={"plan_id": plan_id}).get("Item"))

    def of_conversation(self, conversation_id: str, include_deleted: bool = False) -> list[Plan]:
        """Return the plans of a conversation, newest first."""
        items = query_items(
            self._table,
            IndexName="by_conversation",
            KeyConditionExpression=Key("conversation_id").eq(conversation_id),
            ScanIndexForward=False,
        )
        return [read_record(Plan, item) for item in items if include_deleted or not item["deleted"]]

    def update(self, plan_id: str, fields: dict[str, Any]) -> Plan | None:
        """Return None if the plan does not exist."""
        return _read_plan(set_fields(self._table, {"plan_id": plan_id}, fields))


def new_plan_id() -> str:
    return uuid.uuid4().hex


def _key(plan_id: str, section_id: str) -> dict[str, str]:
    return {"plan_id": plan_id, "section_id": section_id}


def _read_section(item: dict[str, Any]) -> Section:
    """The table keeps the questions as a map, so that one request can change one answer."""
    questions = [
        Question(question_id, int(question["number"]), question["text"], question["answer"])
        for question_id, question in item["questions"].items()
    ]
    questions.sort(key=lambda question: question.number)
    return read_record(
        Section, {**item, "questions": tuple(questions), "answers_version": int(item["answers_version"])}
    )


def _read_plan(item: dict[str, Any] | None) -> Plan | None:
    return read_record(Plan, item) if item else None
