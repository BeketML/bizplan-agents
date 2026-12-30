"""AgentCore entry point of the orchestrator."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from bizplan.agents.advisor.orchestrator import Orchestrator
from bizplan.core.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(Orchestrator.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
