"""Plans as the planner sees them, through the API."""

from urllib.parse import quote

from bizplan.core.api_client import ApiClient
from bizplan.plans.models import Section


class PlanClient:
    def __init__(self, api: ApiClient):
        self._api = api

    def open(self, conversation_id: str) -> str:
        """Return the ID of the newest plan of the conversation, or create a plan."""
        path = f"/v1/conversations/{conversation_id}/plans"
        plans = self._api.call("GET", path)["plans"]
        plan = plans[0] if plans else self._api.call("POST", path, json={})
        return plan["plan_id"]

    def save_latest_revision(self, plan_id: str, revision: int) -> None:
        self._api.call("PATCH", f"/v1/plans/{plan_id}", json={"latest_revision": revision})

    def sections(self, plan_id: str) -> list[Section]:
        """Return the sections in the order of the plan."""
        sections = self._api.call("GET", f"/v1/plans/{plan_id}/sections")["sections"]
        return [Section.from_json(section) for section in sections]

    def section(self, plan_id: str, section_id: str) -> Section:
        return Section.from_json(self._api.call("GET", _section_path(plan_id, section_id)))

    def save_answer(self, plan_id: str, section_id: str, question_id: str, answer: str) -> None:
        path = f"{_section_path(plan_id, section_id)}/answers/{_segment(question_id)}"
        self._api.call("PUT", path, json={"answer": answer})

    def save_summary(self, section: Section, summary: str) -> None:
        """Save a summary of these answers. The API refuses it if an answer changed after the section was read."""
        body = {"summary": summary, "answers_version": section.answers_version}
        self._api.call("PUT", f"{_section_path(section.plan_id, section.section_id)}/summary", json=body)


def _section_path(plan_id: str, section_id: str) -> str:
    return f"/v1/plans/{plan_id}/sections/{_segment(section_id)}"


def _segment(model_value: str) -> str:
    # The model gives the ID, so it must not change the path.
    return quote(str(model_value), safe="")
