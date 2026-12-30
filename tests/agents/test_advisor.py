from unittest.mock import MagicMock

import pytest

from bizplan.agents.advisor import agent as advisor_module
from bizplan.agents.advisor.agent import Advisor
from bizplan.agents.advisor.researcher import Researcher


@pytest.fixture
def researcher():
    return Researcher(model=None, prompts=None, prompt_id="p1", knowledge_base=None)


def test_agent_gets_both_tools_and_the_history(
    monkeypatch, collect, services, fake_agent, fake_api, message_json, researcher
):
    agent = fake_agent([{"event": {"messageStop": {}}}])
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(advisor_module, "create_agent", create_agent)
    messages = [message_json("Hi"), message_json("Bread", "assistant")]
    api = fake_api({"/v1/conversations/c1/messages": {"messages": messages}})

    advisor = Advisor(services(api, title="Bakery"), "p1", researcher)
    events = collect(advisor.handle({"message": "Hi", "conversation_id": "c1"}))

    assert events == [
        {"type": "conversation_title", "title": "Bakery"},
        {"type": "model_chunk", "chunk": {"messageStop": {}}},
    ]
    assert agent.prompt == "[assistant]\nBread\n\n[user]\nHi\n|Hi"
    _, system_prompt, tools = create_agent.call_args.args
    assert system_prompt == "system"
    assert [tool.tool_name for tool in tools] == ["ask_researcher", "explain_plan_mode"]


def test_message_without_a_conversation_does_not_call_the_api(
    monkeypatch, collect, services, fake_agent, fake_api, researcher
):
    agent = fake_agent([{"message": {"role": "assistant"}}])
    monkeypatch.setattr(advisor_module, "create_agent", lambda *args: agent)
    advisor = Advisor(services(fake_api(), title="Bakery"), "p1", researcher)
    assert collect(advisor.handle({"message": "Hi"})) == [{"type": "model_message", "message": {"role": "assistant"}}]
    assert agent.prompt == "|Hi"


def test_from_env_needs_no_network():
    assert isinstance(Advisor.from_env(), Advisor)
