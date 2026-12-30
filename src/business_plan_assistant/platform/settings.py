"""Settings from environment variables."""

import os
from dataclasses import dataclass


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Set the environment variable {name}. The README lists all variables.")
    return value


@dataclass(frozen=True)
class AgentSettings:
    """Settings that both agents use."""

    api_base_url: str
    aws_region: str
    model_id: str
    title_model_id: str
    budget_tokens: int
    max_tokens: int
    chat_history_limit: int

    @classmethod
    def from_env(cls) -> "AgentSettings":
        model_id = os.environ.get("MODEL_ID", "eu.anthropic.claude-sonnet-4-20250514-v1:0")
        return cls(
            api_base_url=require_env("API_BASE_URL"),
            aws_region=os.environ.get("AWS_REGION", "eu-central-1"),
            model_id=model_id,
            title_model_id=os.environ.get("TITLE_MODEL_ID", model_id),
            budget_tokens=int(os.environ.get("BUDGET_TOKENS", "2048")),
            max_tokens=int(os.environ.get("MAX_TOKENS", "4096")),
            chat_history_limit=int(os.environ.get("CHAT_HISTORY_LIMIT", "8")),
        )
