from dataclasses import dataclass

import boto3
from strands.models import Model

from business_plan_assistant.agents.model import create_model, create_title_model
from business_plan_assistant.agents.prompts import PromptStore
from business_plan_assistant.chats.client import ChatClient
from business_plan_assistant.chats.titles import TitleWriter
from business_plan_assistant.platform.api_client import ApiClient
from business_plan_assistant.platform.settings import AgentSettings


@dataclass(frozen=True)
class Services:
    """What both agents need to answer a request."""

    api: ApiClient
    chats: ChatClient
    titles: TitleWriter
    prompts: PromptStore
    model: Model

    @classmethod
    def create(cls, settings: AgentSettings) -> "Services":
        api = ApiClient(settings.api_base_url)
        chats = ChatClient(api, settings.chat_history_limit)
        return cls(
            api=api,
            chats=chats,
            titles=TitleWriter(chats, create_title_model(settings)),
            prompts=PromptStore(boto3.client("bedrock-agent", region_name=settings.aws_region)),
            model=create_model(settings),
        )
