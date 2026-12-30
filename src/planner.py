"""AgentCore entry point of the planner."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from bizplan.agents.planner.agent import Planner
from bizplan.core.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(Planner.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
