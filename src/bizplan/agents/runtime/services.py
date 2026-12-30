from dataclasses import dataclass

import boto3
from strands.models import Model

from bizplan.agents.runtime.model import create_model, create_utility_model
from bizplan.agents.runtime.prompts import PromptStore
from bizplan.agents.runtime.titles import TitleWriter
from bizplan.conversations.client import ConversationClient
from bizplan.core.api_client import ApiClient
from bizplan.core.settings import AgentSettings


@dataclass(frozen=True)
class Services:
    """What both deployed agents need to answer a request."""

    api: ApiClient
    conversations: ConversationClient
    title_writer: TitleWriter
    prompts: PromptStore
    model: Model
    utility_model: Model

    @classmethod
    def create(cls, settings: AgentSettings) -> "Services":
        api = ApiClient(settings.api_url)
        conversations = ConversationClient(api, settings.history_limit)
        utility_model = create_utility_model(settings)
        return cls(
            api=api,
            conversations=conversations,
            title_writer=TitleWriter(conversations, utility_model),
            prompts=PromptStore(boto3.client("bedrock-agent", region_name=settings.aws_region)),
            model=create_model(settings),
            utility_model=utility_model,
        )
