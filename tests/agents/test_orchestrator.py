from unittest.mock import MagicMock

import pytest

from business_plan_assistant.agents import orchestrator
from business_plan_assistant.agents.consultant import Consultant
from business_plan_assistant.agents.orchestrator import Orchestrator


@pytest.fixture
def consultant():
    return Consultant(model=None, prompts=None, prompt_id="p1", knowledge_base=None)


def test_agent_gets_both_tools_and_the_history(monkeypatch, collect, services, fake_agent, fake_api, consultant):
    agent = fake_agent([{"event": {"messageStop": {}}}])
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(orchestrator, "create_agent", create_agent)
    messages = [{"is_user": True, "content": {"text": "Hi"}}, {"is_user": False, "content": {"text": "Bread"}}]
    api = fake_api({"/chats/c1/messages": {"messages": messages}})

    stream = Orchestrator(services(api, title="Bakery"), "p1", consultant).handle({"prompt": "Hi", "chat_id": "c1"})

    assert collect(stream) == [{"title": "Bakery"}, {"event": {"messageStop": {}}}]
    assert agent.prompt == "[AI]\nBread\n\n[USER]\nHi\n|Hi"
    _, system_prompt, tools = create_agent.call_args.args
    assert system_prompt == "system"
    assert [tool.tool_name for tool in tools] == ["consultant_manager", "business_plan_manager"]


def test_question_without_a_chat_does_not_call_the_api(
    monkeypatch, collect, services, fake_agent, fake_api, consultant
):
    agent = fake_agent([{"message": {"role": "assistant"}}])
    monkeypatch.setattr(orchestrator, "create_agent", lambda *args: agent)
    stream = Orchestrator(services(fake_api(), title="Bakery"), "p1", consultant).handle({"prompt": "Hi"})
    assert collect(stream) == [{"message": {"role": "assistant"}}]
    assert agent.prompt == "|Hi"


def test_from_env_needs_no_network():
    assert isinstance(Orchestrator.from_env(), Orchestrator)
