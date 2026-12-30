from unittest.mock import MagicMock

from business_plan_assistant.agents import consultant
from business_plan_assistant.agents.consultant import Consultant
from business_plan_assistant.agents.navigation import open_business_plan_mode
from business_plan_assistant.agents.prompts import Prompt
from business_plan_assistant.knowledge.search import KnowledgeBase


def create_consultant(search_client=None) -> Consultant:
    prompts = MagicMock()
    prompts.get.return_value = Prompt("system", "Q: {{query}}{{chat_history}}")
    return Consultant("model", prompts, "p1", KnowledgeBase(search_client, "k1"))


def test_consultant_gets_the_question_and_the_search_tool(monkeypatch):
    agent = MagicMock(return_value="We sell bread.")
    create_agent = MagicMock(return_value=agent)
    monkeypatch.setattr(consultant, "create_agent", create_agent)

    assert create_consultant().answer("What do you sell?") == "We sell bread."
    agent.assert_called_once_with("Q: What do you sell?")
    model, system_prompt, tools = create_agent.call_args.args
    assert (model, system_prompt) == ("model", "system")
    assert [tool.tool_name for tool in tools] == ["search_vector_db"]


def test_consultant_failure_is_a_text_for_the_orchestrator(monkeypatch):
    monkeypatch.setattr(consultant, "create_agent", MagicMock(side_effect=RuntimeError("internal")))
    assert create_consultant().answer("Hi") == "Error: the consultant is not available."


def test_search_returns_text_for_each_case():
    client = MagicMock()
    search = create_consultant(client).search

    client.retrieve.return_value = {"retrievalResults": [{"content": {"text": "A"}}, {"content": {"text": "B"}}]}
    assert search("bread") == "A\n\nB"

    client.retrieve.return_value = {"retrievalResults": []}
    assert search("bread") == "No relevant information found."

    client.retrieve.side_effect = RuntimeError("internal")
    assert search("bread") == "Error: the knowledge base is not available."


def test_navigation_uses_the_language_of_the_question():
    assert "Create a Business Plan" in open_business_plan_mode("en")
    assert "Бизнес-жоспар" in open_business_plan_mode("kk")
    assert open_business_plan_mode("de") == open_business_plan_mode("ru")
