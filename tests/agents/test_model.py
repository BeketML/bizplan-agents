from strands.tools.executors import SequentialToolExecutor

from bizplan.agents.runtime.model import create_agent, create_model
from bizplan.core.settings import AgentSettings


def test_tools_run_one_after_another():
    agent = create_agent(create_model(AgentSettings.from_env()), "system", [])
    assert isinstance(agent.tool_executor, SequentialToolExecutor)
