"""AgentCore entry point of the plan writer."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from business_plan_assistant.agents.plan_writer import PlanWriter
from business_plan_assistant.platform.logs import setup_logging

app = BedrockAgentCoreApp()
app.entrypoint(PlanWriter.from_env().handle)

if __name__ == "__main__":
    setup_logging()
    app.run()
