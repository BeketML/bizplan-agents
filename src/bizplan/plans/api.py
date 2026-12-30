"""Lambda with the routes of plans, sections, answers and summaries. The handler is `lambda_handler`."""

from dataclasses import asdict
from typing import Any

from aws_lambda_powertools.event_handler.exceptions import BadRequestError, NotFoundError, ServiceError

from bizplan.core.dynamodb import open_table
from bizplan.core.http_api import create_api, no_content, read_body, read_flag, read_integer, read_text
from bizplan.plans.models import Plan, Section, SectionStatus
from bizplan.plans.repository import PlanRepository, SectionRepository, new_plan_id
from bizplan.plans.rules import progress_percent
from bizplan.plans.template import load_template

DEFAULT_TITLE = "Business plan"

api = create_api()
plans = PlanRepository(open_table("PLANS_TABLE"))
sections = SectionRepository(open_table("SECTIONS_TABLE"))


def lambda_handler(event: dict, context: Any) -> dict:
    return api.resolve(event, context)


@api.post("/v1/conversations/<conversation_id>/plans")
def create_plan(conversation_id: str):
    fields = {"title": DEFAULT_TITLE, "description": "", **_read_plan_texts(read_body(api))}
    plan_id = new_plan_id()
    # The sections come first. If this fails, the conversation has no plan and the next request tries again.
    created = sections.create_all(plan_id, load_template())
    return _plan_json(plans.add(plan_id, conversation_id, **fields), created), 201


@api.get("/v1/conversations/<conversation_id>/plans")
def list_plans(conversation_id: str):
    found = plans.of_conversation(conversation_id, read_flag(api, "include_deleted"))
    return {"plans": [_plan_json(plan, sections.of_plan(plan.plan_id)) for plan in found]}


@api.get("/v1/plans/<plan_id>")
def get_plan(plan_id: str):
    plan = plans.find(plan_id)
    if not plan:
        raise _plan_not_found(plan_id)
    return _plan_json(plan, sections.of_plan(plan_id))


@api.patch("/v1/plans/<plan_id>")
def update_plan(plan_id: str):
    body = read_body(api)
    fields: dict[str, Any] = _read_plan_texts(body)
    if "latest_revision" in body:
        fields["latest_revision"] = read_integer(body, "latest_revision", minimum=1)
    if not fields:
        raise BadRequestError("title, description or latest_revision is required")
    plan = plans.update(plan_id, fields)
    if not plan:
        raise _plan_not_found(plan_id)
    return _plan_json(plan, sections.of_plan(plan_id))


@api.delete("/v1/plans/<plan_id>")
def delete_plan(plan_id: str):
    if not plans.update(plan_id, {"deleted": True}):
        raise _plan_not_found(plan_id)
    return no_content()


@api.get("/v1/plans/<plan_id>/sections")
def list_sections(plan_id: str):
    status = api.current_event.get_query_string_value("status")
    if status is not None and status not in list(SectionStatus):
        raise BadRequestError(f"status must be one of {', '.join(SectionStatus)}")
    found = sections.of_plan(plan_id)
    if not found:
        raise _plan_not_found(plan_id)
    return {"sections": [section.to_json() for section in found if status in (None, section.status)]}


@api.get("/v1/plans/<plan_id>/sections/<section_id>")
def get_section(plan_id: str, section_id: str):
    return _find_section(plan_id, section_id).to_json()


@api.put("/v1/plans/<plan_id>/sections/<section_id>/answers/<question_id>")
def save_answer(plan_id: str, section_id: str, question_id: str):
    # An empty text removes the answer.
    answer = read_text(read_body(api), "answer", allow_empty=True).strip() or None
    section = sections.save_answers(plan_id, section_id, {question_id: answer})
    if not section:
        raise NotFoundError(f"Question {question_id} of section {section_id} not found")
    return section.to_json()


@api.delete("/v1/plans/<plan_id>/sections/<section_id>/answers")
def delete_answers(plan_id: str, section_id: str):
    section = _find_section(plan_id, section_id)
    sections.save_answers(plan_id, section_id, {question.question_id: None for question in section.questions})
    return no_content()


@api.put("/v1/plans/<plan_id>/sections/<section_id>/summary")
def save_summary(plan_id: str, section_id: str):
    body = read_body(api)
    summary = read_text(body, "summary")
    answers_version = read_integer(body, "answers_version", minimum=0)
    if not _find_section(plan_id, section_id).is_complete:
        raise ServiceError(409, f"Section {section_id} has questions without an answer")
    section = sections.save_summary(plan_id, section_id, summary, answers_version)
    if not section:
        raise ServiceError(409, f"The answers of section {section_id} changed")
    return section.to_json()


def _read_plan_texts(body: dict) -> dict[str, str]:
    """Return the title and the description if the request has them."""
    fields = {}
    if "title" in body:
        fields["title"] = read_text(body, "title")
    if "description" in body:
        fields["description"] = read_text(body, "description", allow_empty=True)
    return fields


def _plan_json(plan: Plan, plan_sections: list[Section]) -> dict[str, Any]:
    return {**asdict(plan), "progress_percent": progress_percent(plan_sections)}


def _find_section(plan_id: str, section_id: str) -> Section:
    section = sections.find(plan_id, section_id)
    if not section:
        raise NotFoundError(f"Section {section_id} not found")
    return section


def _plan_not_found(plan_id: str) -> NotFoundError:
    return NotFoundError(f"Plan {plan_id} not found")
