"""Lambda that finds passages for a message, for clients without an agent. The handler is `lambda_handler`."""

from dataclasses import asdict
from itertools import islice
from typing import Any

import boto3
from botocore.config import Config

from bizplan.conversations.models import write_history
from bizplan.conversations.repository import MessageRepository
from bizplan.core.dynamodb import open_table
from bizplan.core.http_api import create_api, logger, read_body, read_text
from bizplan.core.settings import require_env
from bizplan.passages.knowledge_base import KnowledgeBase, Passage
from bizplan.passages.search_query import SearchQueryWriter

HISTORY_LIMIT = 5
MIN_DOCUMENT_SCORE = 0.5
DOCUMENTS_PREFIX = f"s3://{require_env('DOCUMENTS_BUCKET')}/"

api = create_api()
messages = MessageRepository(open_table("MESSAGES_TABLE"))
knowledge_base = KnowledgeBase(boto3.client("bedrock-agent-runtime"), require_env("KNOWLEDGE_BASE_ID"))
search_query_writer = SearchQueryWriter(
    boto3.client("bedrock-runtime", config=Config(retries={"max_attempts": 3, "mode": "adaptive"})),
    require_env("MODEL_ID"),
)


def lambda_handler(event: dict, context: Any) -> dict:
    return api.resolve(event, context)


# POST and not GET, because the text of a user must not be in a URL.
@api.post("/v1/passage-searches")
def search_passages():
    body = read_body(api)
    conversation_id = read_text(body, "conversation_id")
    message = read_text(body, "message")

    search_query, token_usage = search_query_writer.write(_history(conversation_id), message)
    passages = knowledge_base.search(search_query)
    logger.info(
        "Found %d passages, %d input and %d output tokens",
        len(passages),
        token_usage.input_tokens,
        token_usage.output_tokens,
    )
    return {
        "search_query": search_query,
        "passages": [
            {"text": passage.text, "score": passage.score, "document": _document(passage)} for passage in passages
        ],
        "documents": _best_documents(passages),
        "token_usage": asdict(token_usage),
    }


def _history(conversation_id: str) -> str:
    """Return the history. The search also works without it."""
    try:
        found = messages.of_conversation(conversation_id, Limit=HISTORY_LIMIT)
        return write_history(islice(found, HISTORY_LIMIT))
    except Exception:
        logger.exception("Cannot load the history of conversation %s", conversation_id)
        return ""


def _document(passage: Passage) -> str | None:
    return passage.document_uri.removeprefix(DOCUMENTS_PREFIX) or None


def _best_documents(passages: list[Passage]) -> list[str]:
    """Return the documents of the passages with a good score, without duplicates."""
    documents = [_document(passage) for passage in passages if passage.score > MIN_DOCUMENT_SCORE]
    return list(dict.fromkeys(filter(None, documents)))
