from collections.abc import Callable

from pydantic import BaseModel
from strands import Agent
from strands.models import BedrockModel, Model
from strands.tools.executors import SequentialToolExecutor

from bizplan.core.settings import AgentSettings


def create_model(settings: AgentSettings) -> BedrockModel:
    return BedrockModel(
        model_id=settings.model_id,
        region_name=settings.aws_region,
        additional_request_fields={"thinking": {"type": "enabled", "budget_tokens": settings.thinking_tokens}},
        max_tokens=settings.max_output_tokens,
    )


def create_utility_model(settings: AgentSettings) -> BedrockModel:
    """Create the model for short tasks, without thinking."""
    return BedrockModel(
        model_id=settings.utility_model_id, region_name=settings.aws_region, max_tokens=settings.max_output_tokens
    )


def create_agent(model: Model, system_prompt: str, tools: list[Callable]) -> Agent:
    return Agent(
        model=model,
        system_prompt=system_prompt,
        tools=tools,
        callback_handler=None,
        # In parallel, list_next_questions and create_revision can read the plan before an answer is saved.
        tool_executor=SequentialToolExecutor(),
    )


def generate[T: BaseModel](model: Model, system_prompt: str, prompt: str, output_type: type[T]) -> T:
    """Run one short task without tools and return its structured output."""
    agent = Agent(model=model, system_prompt=system_prompt, callback_handler=None)
    return agent(prompt, structured_output_model=output_type).structured_output
