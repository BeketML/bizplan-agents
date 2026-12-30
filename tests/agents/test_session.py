from unittest.mock import MagicMock

from bizplan.agents.planner.session import PlanSession
from bizplan.plans.client import PlanClient
from bizplan.plans.revision_store import RevisionStore

SECTIONS = "/v1/plans/p1/sections"


def open_session(api, s3=None, summary_writer=None) -> PlanSession:
    return PlanSession("p1", "en", PlanClient(api), summary_writer, RevisionStore(s3, "plans"))


def test_only_changed_sections_are_summarized(fake_api, section_json):
    sections = [
        section_json("1", "a", answers_version=4),
        section_json("2", "b", summary="Current"),
        section_json("3", None),
    ]
    api = fake_api({SECTIONS: {"sections": sections}})
    summary_writer = MagicMock()
    summary_writer.write.return_value = "New"
    session = open_session(api, summary_writer=summary_writer)
    found = session.sections()

    assert session.summarize(found) is True
    summary_writer.write.assert_called_once_with(found[0])
    assert api.writes == [("PUT", f"{SECTIONS}/s1/summary", {"summary": "New", "answers_version": 4})]
    assert session.summarize(found[1:]) is False


def test_one_failed_summary_does_not_stop_the_others(fake_api, section_json):
    api = fake_api({SECTIONS: {"sections": [section_json("1", "a"), section_json("2", "b")]}})
    summary_writer = MagicMock()
    summary_writer.write.side_effect = [RuntimeError("internal"), "New"]
    session = open_session(api, summary_writer=summary_writer)

    assert session.summarize(session.sections()) is True
    assert [path for _, path, _ in api.writes] == [f"{SECTIONS}/s2/summary"]


def test_create_revision(fake_api, section_json, s3):
    api = fake_api({SECTIONS: {"sections": [section_json("1", "Bread")]}})
    session = open_session(api, s3)
    session.create_revision()
    assert session.revision == 1
    assert api.writes == [("PATCH", "/v1/plans/p1", {"latest_revision": 1})]
    assert b"Bread" in s3.get_object(Bucket="plans", Key="plans/p1/revisions/1.md")["Body"].read()


def test_revision_stays_valid_if_the_plan_is_not_updated(fake_api, section_json, s3):
    api = fake_api({SECTIONS: {"sections": [section_json("1", "Bread")]}, "/v1/plans/p1": RuntimeError("internal")})
    session = open_session(api, s3)
    session.create_revision()
    assert session.revision == 1
