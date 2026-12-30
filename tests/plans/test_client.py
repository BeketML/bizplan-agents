from bizplan.plans.client import PlanClient
from bizplan.plans.models import Section

PLANS = "/v1/conversations/c1/plans"


def test_open_uses_the_newest_plan_or_creates_one(fake_api):
    api = fake_api({PLANS: {"plans": [{"plan_id": "newest"}, {"plan_id": "old"}]}})
    assert PlanClient(api).open("c1") == "newest"
    assert api.writes == []

    api = fake_api({PLANS: {"plans": []}})
    assert PlanClient(api).open("c1") == "new"
    assert api.writes == [("POST", PLANS, {})]


def test_ids_from_the_model_cannot_change_the_path(fake_api):
    api = fake_api()
    PlanClient(api).save_answer("p1", "../../p2/sections/risks", "../summary", "Bread")
    path = "/v1/plans/p1/sections/..%2F..%2Fp2%2Fsections%2Frisks/answers/..%2Fsummary"
    assert api.writes == [("PUT", path, {"answer": "Bread"})]


def test_summary_has_the_version_of_its_answers(fake_api, section_json):
    api = fake_api()
    PlanClient(api).save_summary(Section.from_json(section_json("5.1", "a", answers_version=3)), "Text")
    body = {"summary": "Text", "answers_version": 3}
    assert api.writes == [("PUT", "/v1/plans/p1/sections/s5.1/summary", body)]


def test_section_survives_the_way_through_the_api(fake_api, section_json):
    section = Section.from_json(section_json("1", "a", None))
    api = fake_api({"/v1/plans/p1/sections/s1": section.to_json()})
    assert PlanClient(api).section("p1", "s1") == section
