"""AgentCore entry point of the orchestrator."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from business_plan_assistant.agents.orchestrator import Orchestrator
from business_plan_assistant.platform.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(Orchestrator.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
