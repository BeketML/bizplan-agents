import pytest

from bizplan.plans import api
from bizplan.plans.template import load_template

PLANS = "/v1/conversations/c1/plans"


@pytest.fixture
def call(tables, s3, send):
    load_template.cache_clear()
    return lambda *args, **kwargs: send(api.lambda_handler, *args, **kwargs)


@pytest.fixture
def plan(call) -> str:
    """The path of a new plan."""
    return f"/v1/plans/{call('POST', PLANS, {})[1]['plan_id']}"


def error(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def test_new_plan_has_the_questions_of_the_template(call):
    status, plan = call("POST", PLANS, {})
    assert status == 201
    assert (plan["conversation_id"], plan["title"], plan["description"]) == ("c1", "Business plan", "")
    assert (plan["latest_revision"], plan["deleted"], plan["progress_percent"]) == (None, False, 0)
    assert call("GET", PLANS) == (200, {"plans": [plan]})
    assert call("GET", f"/v1/plans/{plan['plan_id']}") == (200, plan)

    _, body = call("GET", f"/v1/plans/{plan['plan_id']}/sections")
    assert len(body["sections"]) == 12
    first = body["sections"][0]
    assert (first["section_id"], first["title"]) == ("project_summary", "Project summary")
    assert (first["status"], first["summary"], first["answers_version"]) == ("open", None, 0)
    question = {"question_id": "project_name", "number": 1, "text": "What is the name of the project?", "answer": None}
    assert first["questions"][0] == question
    assert [question["number"] for question in first["questions"]] == [1, 2, 3, 4, 5, 6, 7]


def test_plan_is_not_created_without_the_template(call, s3, tables):
    s3.delete_object(Bucket="template", Key="plan_template.json")
    expected = (500, error("internal_error", "An unexpected server error occurred."))
    assert call("POST", PLANS, {}) == expected
    assert tables["plans"].scan()["Items"] == []


def test_plans_are_newest_first(call, tables):
    ids = [call("POST", PLANS, {"title": title})[1]["plan_id"] for title in ("first", "second")]
    for day, plan_id in enumerate(ids, 1):
        tables["plans"].update_item(
            Key={"plan_id": plan_id},
            UpdateExpression="SET created_at = :created_at",
            ExpressionAttributeValues={":created_at": f"2027-03-0{day}T09:00:00.000Z"},
        )
    _, body = call("GET", PLANS)
    assert [plan["title"] for plan in body["plans"]] == ["second", "first"]


def test_change_and_delete_a_plan(call, plan):
    status, changed = call("PATCH", plan, {"latest_revision": 2, "description": "Bread", "unknown": 1})
    assert (status, changed["latest_revision"], changed["description"]) == (200, 2, "Bread")
    assert changed["title"] == "Business plan"
    assert "unknown" not in changed
    assert call("GET", plan) == (200, changed)

    assert call("DELETE", plan) == (204, None)
    assert call("GET", PLANS) == (200, {"plans": []})
    assert len(call("GET", PLANS, query={"include_deleted": "true"})[1]["plans"]) == 1


def test_sections_are_in_the_order_of_the_plan(call, plan):
    _, body = call("GET", f"{plan}/sections")
    numbers = [section["number"] for section in body["sections"]]
    assert numbers == ["1", "2", "3", "4", "5.1", "5.2", "5.3", "6", "7", "8", "9", "10"]


def test_status_follows_the_answers_and_the_summary(call, plan):
    section = f"{plan}/sections/production_program"
    status, body = call("PUT", f"{section}/answers/products", {"answer": " Bread "})
    assert (status, body["status"], body["answers_version"]) == (200, "open", 1)
    assert [question["answer"] for question in body["questions"]] == ["Bread", None]
    assert call("GET", plan)[1]["progress_percent"] == 2  # 1 of 42

    _, body = call("PUT", f"{section}/answers/volumes", {"answer": "100"})
    assert body["status"] == "changed"
    status, body = call("PUT", f"{section}/summary", {"summary": "Text", "answers_version": 2})
    assert (status, body["status"], body["summary"]) == (200, "summarized", "Text")
    _, found = call("GET", f"{plan}/sections", query={"status": "summarized"})
    assert found == {"sections": [body]}
    assert len(call("GET", f"{plan}/sections", query={"status": "open"})[1]["sections"]) == 11

    call("PUT", f"{section}/answers/volumes", {"answer": "200"})
    _, body = call("GET", section)
    assert (body["status"], body["summary"], body["answers_version"]) == ("changed", None, 3)


def test_summary_must_describe_the_current_answers(call, plan):
    section = f"{plan}/sections/implementation_plan"
    body = {"summary": "Text", "answers_version": 0}
    open_section = error("conflict", "Section implementation_plan has questions without an answer")
    assert call("PUT", f"{section}/summary", body) == (409, open_section)

    call("PUT", f"{section}/answers/key_actions", {"answer": "Open the bakery"})
    changed = error("conflict", "The answers of section implementation_plan changed")
    assert call("PUT", f"{section}/summary", body) == (409, changed)
    assert call("GET", section)[1]["summary"] is None


def test_remove_answers(call, plan):
    section = f"{plan}/sections/project_description"
    for question_id in ("concept", "target_audience"):
        call("PUT", f"{section}/answers/{question_id}", {"answer": "Bread"})

    _, body = call("PUT", f"{section}/answers/concept", {"answer": ""})
    assert [question["answer"] for question in body["questions"]] == [None, "Bread", None]
    assert call("DELETE", f"{section}/answers") == (204, None)
    _, body = call("GET", section)
    assert [question["answer"] for question in body["questions"]] == [None, None, None]


def test_not_found(call, plan):
    no_plan = (404, error("not_found", "Plan p9 not found"))
    assert call("GET", "/v1/plans/p9") == no_plan
    assert call("PATCH", "/v1/plans/p9", {"title": "Bakery"}) == no_plan
    assert call("DELETE", "/v1/plans/p9") == no_plan
    assert call("GET", "/v1/plans/p9/sections") == no_plan

    no_section = (404, error("not_found", "Section risk not found"))
    path = f"{plan}/sections/risk"
    assert call("GET", path) == no_section
    assert call("DELETE", f"{path}/answers") == no_section
    assert call("PUT", f"{path}/summary", {"summary": "Text", "answers_version": 0}) == no_section

    no_question = "Question {} of section {} not found"
    answer = {"answer": "Bread"}
    expected = (404, error("not_found", no_question.format("market_risks", "risk")))
    assert call("PUT", f"{path}/answers/market_risks", answer) == expected
    expected = (404, error("not_found", no_question.format("other", "risks")))
    assert call("PUT", f"{plan}/sections/risks/answers/other", answer) == expected


def test_invalid_requests(call, plan):
    message = "status must be one of open, changed, summarized"
    assert call("GET", f"{plan}/sections", query={"status": "done"}) == (400, error("invalid_request", message))
    assert call("PATCH", plan, {"unknown": 1})[0] == 400
    assert call("PATCH", plan, {"title": ""})[0] == 400
    for revision in ("2", 0, True, None):
        assert call("PATCH", plan, {"latest_revision": revision})[0] == 400
    answer = f"{plan}/sections/risks/answers/market_risks"
    assert call("PUT", answer, {})[0] == 400
    assert call("PUT", answer, {"answer": 5})[0] == 400
    assert call("PUT", f"{plan}/sections/risks/summary", {"summary": "Text"})[0] == 400
    assert call("POST", PLANS, {"title": 5})[0] == 400
