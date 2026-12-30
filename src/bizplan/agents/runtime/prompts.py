"""Prompts from Amazon Bedrock Prompt Management."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Prompt:
    system: str
    user: str


class PromptStore:
    def __init__(self, bedrock_agent):
        self._client = bedrock_agent

    def get(self, prompt_id: str) -> Prompt:
        """Return the current draft of a chat prompt."""
        variant = self._client.get_prompt(promptIdentifier=prompt_id)["variants"][0]
        chat = variant["templateConfiguration"]["chat"]
        return Prompt(system=chat["system"][0]["text"], user=chat["messages"][0]["content"][0]["text"])


def render(template: str, **values: str) -> str:
    """Fill {name} and {{name}}. Other braces, and braces inside the values, stay as they are."""
    return re.sub(
        r"\{\{\s*(\w+)\s*\}\}|\{(\w+)\}",
        lambda match: values.get(match[1] or match[2], match[0]),
        template,
    )
