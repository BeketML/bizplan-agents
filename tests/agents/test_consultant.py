from unittest.mock import MagicMock

from bizplan.agents.advisor import consultant
from bizplan.agents.advisor.consultant import Consultant
from bizplan.agents.advisor.navigation import show_plan_mode
from bizplan.agents.runtime.prompts import Prompt
from bizplan.knowledge.search import KnowledgeBase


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
    assert "Create a Business Plan" in show_plan_mode("en")
    assert "Бизнес-жоспар" in show_plan_mode("kk")
    assert show_plan_mode("de") == show_plan_mode("ru")
