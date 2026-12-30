from unittest.mock import MagicMock

import pytest

from bizplan.agents.advisor import orchestrator
from bizplan.agents.advisor.consultant import Consultant
from bizplan.agents.advisor.orchestrator import Orchestrator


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
    assert [tool.tool_name for tool in tools] == ["ask_company_expert", "open_plan_mode"]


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
