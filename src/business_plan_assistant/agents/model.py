from collections.abc import Callable

from strands import Agent
from strands.models import BedrockModel, Model
from strands.tools.executors import SequentialToolExecutor

from business_plan_assistant.platform.settings import AgentSettings


def create_model(settings: AgentSettings) -> BedrockModel:
    return BedrockModel(
        model_id=settings.model_id,
        region_name=settings.aws_region,
        additional_request_fields={"thinking": {"type": "enabled", "budget_tokens": settings.budget_tokens}},
        max_tokens=settings.max_tokens,
    )


def create_title_model(settings: AgentSettings) -> BedrockModel:
    return BedrockModel(model_id=settings.title_model_id, region_name=settings.aws_region, max_tokens=500)


def create_agent(model: Model, system_prompt: str, tools: list[Callable]) -> Agent:
    return Agent(
        model=model,
        system_prompt=system_prompt,
        tools=tools,
        callback_handler=None,
        # In parallel, get_next_questions and generate_document can read the plan before an answer is saved.
        tool_executor=SequentialToolExecutor(),
    )
