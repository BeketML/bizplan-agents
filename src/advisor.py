"""AgentCore entry point of the advisor."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from bizplan.agents.advisor.agent import Advisor
from bizplan.core.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(Advisor.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
