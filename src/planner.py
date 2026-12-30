"""AgentCore entry point of the plan writer."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from bizplan.agents.planner.writer import PlanWriter
from bizplan.core.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(PlanWriter.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
