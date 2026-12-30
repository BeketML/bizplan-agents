"""Rewrites a message as a search query that is clear without the history."""

import json
from dataclasses import dataclass, fields

SYSTEM_PROMPT = """
You get the <history> of a conversation and the latest <message> of the user. Rewrite the message as one standalone search query that contains only the relevant context of the conversation.

Rules:
1. Include the current needs of the user and the requirements from earlier messages.
2. If the history gives the role or the category of the user, include it.
3. Include the specific details that the user gave, such as amounts, places and names of products.
4. Do NOT add details or assumptions that the user did not give.
5. Do NOT add new kinds of questions, for example about advantages, comparisons or documents.
6. If the user asks for a human operator, return the message exactly as it is.
7. Write ONLY in the language of the latest <message>.
8. Return ONLY the search query, without explanations.
"""

USER_PROMPT = """
<history>
{history}
</history>

<message>
{message}
</message>
"""


@dataclass(frozen=True)
class TokenUsage:
    """The names are the names in the response of the model."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0


class SearchQueryWriter:
    def __init__(self, bedrock_runtime, model_id: str):
        self._client = bedrock_runtime
        self._model_id = model_id

    def write(self, history: str, message: str) -> tuple[str, TokenUsage]:
        prompt = USER_PROMPT.format(history=history, message=message)
        request = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4096,
            "temperature": 0.0,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
        }
        response = self._client.invoke_model(modelId=self._model_id, body=json.dumps(request))
        body = json.loads(response["body"].read())
        usage = body.get("usage", {})
        token_usage = TokenUsage(**{field.name: usage.get(field.name, 0) for field in fields(TokenUsage)})
        return body["content"][0]["text"], token_usage
