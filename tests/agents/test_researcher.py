from unittest.mock import MagicMock

from bizplan.agents.advisor import researcher
from bizplan.agents.advisor.plan_mode import explain_plan_mode
from bizplan.agents.advisor.researcher import Researcher
from bizplan.agents.runtime.prompts import Prompt
from bizplan.passages.knowledge_base import KnowledgeBase


def create_researcher(search_client=None) -> Researcher:
    prompts = MagicMock()
    prompts.get.return_value = Prompt("system", "Q: {{message}}")
    return Researcher("model", prompts, "p1", KnowledgeBase(search_client, "k1"))


def test_researcher_gets_the_message_and_the_search_tool(monkeypatch):
    agent = MagicMock(return_value="We sell bread.")
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(researcher, "create_agent", create_agent)

    assert create_researcher().answer("What do you sell?") == "We sell bread."
    agent.assert_called_once_with("Q: What do you sell?")
    model, system_prompt, tools = create_agent.call_args.args
    assert (model, system_prompt) == ("model", "system")
    assert [tool.tool_name for tool in tools] == ["search_passages"]


def test_researcher_failure_is_a_text_for_the_advisor(monkeypatch):
    monkeypatch.setattr(researcher, "create_agent", MagicMock(side_effect=RuntimeError("internal")))
    assert create_researcher().answer("Hi") == "Error: the researcher is not available."


def test_search_returns_text_for_each_case():
    client = MagicMock()
    search = create_researcher(client).search

    client.retrieve.return_value = {"retrievalResults": [{"content": {"text": "A"}}, {"content": {"text": "B"}}]}
    assert search("bread") == "A\n\nB"

    client.retrieve.return_value = {"retrievalResults": []}
    assert search("bread") == "No relevant passages found."

    client.retrieve.side_effect = RuntimeError("internal")
    assert search("bread") == "Error: the knowledge base is not available."


def test_plan_mode_is_explained_in_the_language_of_the_message():
    assert "Create a Business Plan" in explain_plan_mode("en")
    assert "Бизнес-жоспар" in explain_plan_mode("kk")
    assert explain_plan_mode("de") == explain_plan_mode("ru")
