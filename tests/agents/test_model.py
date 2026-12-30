from strands.tools.executors import SequentialToolExecutor

from business_plan_assistant.agents.model import create_agent, create_model
from business_plan_assistant.platform.settings import AgentSettings


def test_tools_run_one_after_another():
    agent = create_agent(create_model(AgentSettings.from_env()), "system", [])
    assert isinstance(agent.tool_executor, SequentialToolExecutor)
