"""Lambda that finds passages for a question in a chat, for clients without an agent. The handler is `lambda_handler`."""

import json
import logging
from dataclasses import asdict
from typing import Any

import boto3
from botocore.config import Config

from business_plan_assistant.chats.models import transcript
from business_plan_assistant.chats.repository import MessageRepository
from business_plan_assistant.knowledge.condense import QueryCondenser
from business_plan_assistant.knowledge.search import KnowledgeBase, Passage
from business_plan_assistant.platform.dynamodb import open_table
from business_plan_assistant.platform.settings import require_env

HISTORY_LIMIT = 5
MIN_SOURCE_SCORE = 0.5
SOURCE_PREFIX = f"s3://{require_env('SOURCE_BUCKET_NAME')}/"

logger = logging.getLogger()
logger.setLevel(logging.INFO)

messages = MessageRepository(open_table("MESSAGES_TABLE"))
knowledge_base = KnowledgeBase(boto3.client("bedrock-agent-runtime"), require_env("KNOWLEDGE_BASE_ID"))
condenser = QueryCondenser(
    boto3.client("bedrock-runtime", config=Config(retries={"max_attempts": 3, "mode": "adaptive"})),
    require_env("MODEL_ID"),
)


def lambda_handler(event: dict, context: Any) -> dict:
    # An HTTP event has the request in "body". A direct invocation has the fields in the event.
    request = event.get("body", event)
    if isinstance(request, str):
        try:
            request = json.loads(request)
        except json.JSONDecodeError:
            return _response(400, {"error": "Invalid JSON"})
    if not isinstance(request, dict) or not request.get("chat_id") or not request.get("query"):
        return _response(400, {"error": "chat_id and query are required"})

    try:
        return _response(200, _retrieve(request["chat_id"], request["query"]))
    except Exception:
        logger.exception("Retrieval failed")
        return _response(500, {"error": "An unexpected server error occurred."})


def _retrieve(chat_id: str, question: str) -> dict:
    history = _history(chat_id)
    query, tokens = condenser.condense(history, question)
    passages = knowledge_base.search(query)
    logger.info(
        "Retrieved %d passages, %d input and %d output tokens",
        len(passages),
        tokens.input_tokens,
        tokens.output_tokens,
    )
    return {
        "chunks": [passage.text for passage in passages],
        "source_documents": _sources(passages),
        "chat_history": history[:500],
        "tokens": {
            "total": tokens.input_tokens + tokens.output_tokens,
            "input": tokens.input_tokens,
            "output": tokens.output_tokens,
            "condense_query": asdict(tokens),
        },
    }


def _history(chat_id: str) -> str:
    """Return the last messages as text. The search also works without them."""
    try:
        return "".join(transcript(messages.of_chat(chat_id, HISTORY_LIMIT)))
    except Exception:
        logger.exception("Cannot load the history of chat %s", chat_id)
        return ""


def _sources(passages: list[Passage]) -> list[str]:
    """Return the documents of the passages with a good score."""
    return [
        passage.source.removeprefix(SOURCE_PREFIX)
        for passage in passages
        if passage.source and passage.score > MIN_SOURCE_SCORE
    ]


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "body": json.dumps(body, ensure_ascii=False),
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        },
    }
