from unittest.mock import MagicMock

import pytest

from bizplan.agents.planner import agent as planner_module
from bizplan.agents.planner.agent import Planner, finish_turn
from bizplan.agents.planner.session import PlanSession
from bizplan.agents.planner.tools import PlanTools
from bizplan.agents.runtime.events import PlanProgress, RevisionCreated, RevisionStarted
from bizplan.plans.client import PlanClient

SECTIONS = "/v1/plans/p1/sections"


@pytest.fixture
def revisions():
    revisions = MagicMock()
    revisions.save.return_value = 3
    return revisions


@pytest.fixture
def open_session(fake_api, revisions):
    """Create a session for a plan with the given sections, and its tools."""

    def open_session(*sections: dict, **responses) -> tuple[PlanSession, PlanTools]:
        plans = PlanClient(fake_api({SECTIONS: {"sections": list(sections)}, **responses}))
        summary_writer = MagicMock()
        summary_writer.write.return_value = "Summary"
        session = PlanSession("p1", "en", plans, summary_writer, revisions)
        return session, PlanTools(session, plans)

    return open_session


def progress(complete: int, total: int, percent: int) -> PlanProgress:
    return PlanProgress(plan_id="p1", complete_sections=complete, total_sections=total, progress_percent=percent)


def test_revision_is_created_when_the_last_section_is_complete(open_session, section_json, collect):
    session, _ = open_session(section_json("1", "a"), section_json("2", "b", summary="Summary"))
    assert collect(finish_turn(session)) == [
        progress(2, 2, 100),
        RevisionStarted(plan_id="p1"),
        RevisionCreated(plan_id="p1", revision=3),
    ]


def test_revision_is_not_created_again_without_changes(open_session, section_json, collect, revisions):
    session, _ = open_session(section_json("1", "a", summary="Summary"))
    assert collect(finish_turn(session)) == [progress(1, 1, 100)]
    revisions.save.assert_not_called()


def test_incomplete_plan_sends_only_the_progress(open_session, section_json, collect, revisions):
    session, _ = open_session(section_json("1", "a", summary="Summary"), section_json("2", "b", None, None))
    assert collect(finish_turn(session)) == [progress(1, 2, 50)]
    revisions.save.assert_not_called()


def test_create_revision_tool(open_session, section_json, collect, revisions):
    session, tools = open_session(section_json("1", None))

    revisions.save.side_effect = RuntimeError("internal")
    assert tools.create_revision() == "Error: the revision is not created."
    assert session.revision is None

    revisions.save.side_effect = None
    assert tools.create_revision() == "Revision 3 is created."
    assert collect(finish_turn(session)) == [RevisionCreated(plan_id="p1", revision=3)]


def test_section_tools(open_session, section_json):
    _, tools = open_session(
        section_json("1", "Bread"),
        section_json("5.1", "Bread", None),
        section_json("6", None),
        **{
            f"{SECTIONS}/s1": section_json("1", "Bread", None),
            f"{SECTIONS}/s3": RuntimeError("internal"),
            f"{SECTIONS}/s3/answers/q1": RuntimeError("internal"),
        },
    )
    assert tools.read_section("s1") == "q1: Q1\nAnswer: Bread\nq2: Q2\nAnswer: none"
    assert tools.read_section("s3") == "Error: cannot read section s3."
    assert tools.save_answer("s1", "q2", "Milk") == "The answer to q2 of section s1 is saved."
    assert tools.save_answer("s3", "q1", "Milk") == "Error: the answer to q1 of section s3 is not saved."
    assert tools.list_next_questions() == "Section s5.1: 5.1. Section 5.1\nq2: Q2"


def test_next_questions_of_a_complete_plan(open_session, section_json):
    _, tools = open_session(section_json("1", "Bread"))
    assert tools.list_next_questions() == "All questions have answers."
    _, tools = open_session(**{SECTIONS: RuntimeError("internal")})
    assert tools.list_next_questions() == "Error: cannot read the next questions."


def test_message_in_a_conversation(monkeypatch, collect, services, fake_agent, fake_api, section_json, revisions):
    agent = fake_agent([{"message": {"role": "assistant"}}])
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(planner_module, "create_agent", create_agent)
    monkeypatch.setattr(planner_module, "detect_language", lambda *args: "kk")
    api = fake_api(
        {
            "/v1/conversations/c1/messages": {"messages": []},
            "/v1/conversations/c1/plans": {"plans": [{"plan_id": "p1"}]},
            SECTIONS: {"sections": [section_json("1", None)]},
        }
    )
    planner = Planner(services(api, "Reply in {{language}}", "{{message}}", "Bakery"), "p1", revisions, "ru")

    assert collect(planner.handle({"message": "Сәлем", "conversation_id": "c1"})) == [
        {"type": "conversation_title", "title": "Bakery"},
        {"type": "model_message", "message": {"role": "assistant"}},
        {
            "type": "plan_progress",
            "plan_id": "p1",
            "complete_sections": 0,
            "total_sections": 1,
            "progress_percent": 0,
        },
    ]
    assert agent.prompt == "Сәлем"
    _, system_prompt, tools = create_agent.call_args.args
    assert system_prompt == "Reply in kk"
    tool_names = [tool.tool_name for tool in tools]
    assert tool_names == ["read_section", "save_answer", "list_next_questions", "create_revision"]


def test_message_without_a_conversation_has_no_plan(monkeypatch, collect, services, fake_agent, fake_api, revisions):
    create_agent = MagicMock(return_value=fake_agent([{"message": {"role": "assistant"}}]))
    monkeypatch.setattr(planner_module, "create_agent", create_agent)
    monkeypatch.setattr(planner_module, "detect_language", lambda *args: "kk")
    planner = Planner(services(fake_api(), "Reply in {{language}}", "{{message}}"), "p1", revisions, "ru")

    events = collect(planner.handle({"message": "Сәлем"}))
    assert events == [{"type": "model_message", "message": {"role": "assistant"}}]
    assert create_agent.call_args.args[1:] == ("Reply in kk", [])


def test_from_env_needs_no_network():
    assert isinstance(Planner.from_env(), Planner)
