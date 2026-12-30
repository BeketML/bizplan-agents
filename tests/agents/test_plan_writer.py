from unittest.mock import MagicMock

import pytest

from business_plan_assistant.agents import plan_writer
from business_plan_assistant.agents.plan_tools import PlanTools
from business_plan_assistant.agents.plan_writer import PlanWriter, finish_turn
from business_plan_assistant.chats.client import ChatClient
from business_plan_assistant.plans.client import PlanClient
from business_plan_assistant.plans.plan import Plan

BLOCKS = "/docs/d1/blocks"
GENERATED = {
    "type": "document_generated",
    "content": "Document generation completed successfully.",
    "doc_id": "d1",
    "version": "v3",
}


@pytest.fixture
def store():
    store = MagicMock()
    store.save.return_value = "v3"
    return store


@pytest.fixture
def open_plan(fake_api, store):
    """Create a plan with the given blocks, and its API."""

    def open_plan(*blocks: dict, **responses) -> tuple[Plan, PlanTools]:
        api = fake_api({BLOCKS: {"blocks": list(blocks)}, **responses})
        plans = PlanClient(api)
        plan = Plan("c1", "d1", "en", plans, ChatClient(api, 8), store)
        return plan, PlanTools(plan, plans)

    return open_plan


def test_document_is_generated_when_the_last_block_is_complete(open_plan, block_record, collect):
    plan, _ = open_plan(block_record("1", "a"), block_record("2", "b", status="COMPLETED"))
    assert collect(finish_turn(plan)) == [
        {"type": "status", "content": "All blocks are filled."},
        {"type": "status", "content": "Document generation started..."},
        GENERATED,
    ]


def test_document_is_not_generated_again_without_changes(open_plan, block_record, collect, store):
    plan, _ = open_plan(block_record("1", "a", status="COMPLETED"))
    assert collect(finish_turn(plan)) == [{"type": "status", "content": "All blocks are filled."}]
    store.save.assert_not_called()


def test_incomplete_plan_reports_progress(open_plan, block_record, collect):
    plan, _ = open_plan(block_record("1", "a", status="COMPLETED"), block_record("2", ""))
    assert collect(finish_turn(plan)) == [{"type": "status", "content": "1 of 2 blocks are filled."}]


def test_generate_document_tool(open_plan, block_record, collect, store):
    plan, tools = open_plan(block_record("1", ""))

    store.save.side_effect = RuntimeError("internal")
    assert tools.generate_document() == "Failed to generate document"
    assert not plan.version

    store.save.side_effect = None
    assert tools.generate_document() == "Document generated and saved"
    assert collect(finish_turn(plan)) == [GENERATED]


def test_block_tools(open_plan, block_record):
    _, tools = open_plan(
        **{
            f"{BLOCKS}/1": {"block": block_record("1", "Bread", "")},
            f"{BLOCKS}/2": {"block": block_record("2")},
            f"{BLOCKS}/3": RuntimeError("internal"),
            f"{BLOCKS}/3/content": RuntimeError("internal"),
            "/docs/d1/questions": {"questions": ["block_id 1: Block 1", "question_2: Q2"]},
        }
    )
    assert tools.get_block_content("1") == (
        "question_1: {'question': 'Q1', 'answer': 'Bread'}\nquestion_2: {'question': 'Q2', 'answer': ''}"
    )
    assert tools.get_block_content("2") == "Block content is empty."
    assert tools.get_block_content("3") == "Failed to fetch block content for block_id 3."
    assert tools.update_block_content("1", "question_2", "Milk") == (
        "Block content updated successfully for block_id 1."
    )
    assert tools.update_block_content("3", "question_1", "Milk") == "Failed to update block content for block_id 3."
    assert tools.get_next_questions() == "block_id 1: Block 1\nquestion_2: Q2"


def test_next_questions_of_a_full_plan(open_plan):
    _, tools = open_plan(**{"/docs/d1/questions": {"questions": []}})
    assert tools.get_next_questions() == "All questions are answered."
    _, tools = open_plan(**{"/docs/d1/questions": RuntimeError("internal")})
    assert tools.get_next_questions() == "Failed to fetch unanswered questions."


def test_request_with_a_chat(monkeypatch, collect, services, fake_agent, fake_api, block_record, store):
    agent = fake_agent([{"message": {"role": "assistant"}}])
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(plan_writer, "create_agent", create_agent)
    api = fake_api(
        {
            "/messages/language": {"language_code": "kk"},
            "/chats/c1/messages": {"messages": []},
            "/chats/c1/docs": {"docs": [{"doc_id": "d1"}]},
            BLOCKS: {"blocks": [block_record("1", "")]},
        }
    )
    writer = PlanWriter(services(api, "Reply in {{language}}", "{{query}}", "Bakery"), "p1", store, "ru")

    assert collect(writer.handle({"prompt": "Сәлем", "chat_id": "c1"})) == [
        {"title": "Bakery"},
        {"message": {"role": "assistant"}},
        {"type": "status", "content": "0 of 1 blocks are filled."},
    ]
    assert agent.prompt == "Сәлем"
    _, system_prompt, tools = create_agent.call_args.args
    assert system_prompt == "Reply in kk"
    assert [tool.tool_name for tool in tools] == [
        "get_block_content",
        "update_block_content",
        "get_next_questions",
        "generate_document",
    ]


def test_request_without_a_chat_has_no_plan(monkeypatch, collect, services, fake_agent, fake_api, store):
    create_agent = MagicMock(return_value=fake_agent([{"message": {"role": "assistant"}}]))
    monkeypatch.setattr(plan_writer, "create_agent", create_agent)
    api = fake_api({"/messages/language": {"language_code": "kk"}})
    writer = PlanWriter(services(api, "Reply in {{language}}", "{{query}}"), "p1", store, "ru")

    assert collect(writer.handle({"prompt": "Сәлем"})) == [{"message": {"role": "assistant"}}]
    assert create_agent.call_args.args[1:] == ("Reply in kk", [])


def test_from_env_needs_no_network():
    assert isinstance(PlanWriter.from_env(), PlanWriter)
