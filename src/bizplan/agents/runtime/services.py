from dataclasses import dataclass

import boto3
from strands.models import Model

from bizplan.agents.runtime.model import create_model, create_title_model
from bizplan.agents.runtime.prompts import PromptStore
from bizplan.chats.client import ChatClient
from bizplan.chats.titles import TitleWriter
from bizplan.core.api_client import ApiClient
from bizplan.core.settings import AgentSettings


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
