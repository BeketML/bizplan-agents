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
    """Settings that both deployed agents use."""

    api_url: str
    aws_region: str
    model_id: str
    utility_model_id: str
    thinking_tokens: int
    max_output_tokens: int
    history_limit: int

    @classmethod
    def from_env(cls) -> "AgentSettings":
        model_id = os.environ.get("MODEL_ID", "eu.anthropic.claude-sonnet-4-20250514-v1:0")
        return cls(
            api_url=require_env("API_URL"),
            aws_region=os.environ.get("AWS_REGION", "eu-central-1"),
            model_id=model_id,
            utility_model_id=os.environ.get("UTILITY_MODEL_ID", model_id),
            thinking_tokens=int(os.environ.get("THINKING_TOKENS", "2048")),
            max_output_tokens=int(os.environ.get("MAX_OUTPUT_TOKENS", "4096")),
            history_limit=int(os.environ.get("HISTORY_LIMIT", "8")),
        )
