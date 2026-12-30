import io
import json
from unittest.mock import MagicMock

import pytest

from bizplan.passages import api
from bizplan.passages.knowledge_base import KnowledgeBase
from bizplan.passages.search_query import SearchQueryWriter

PATH = "/v1/passage-searches"


@pytest.fixture
def model(monkeypatch):
    client = MagicMock()
    answer = {"content": [{"text": "standalone"}], "usage": {"input_tokens": 3, "output_tokens": 2}}
    client.invoke_model.return_value = {"body": io.BytesIO(json.dumps(answer).encode())}
    monkeypatch.setattr(api, "search_query_writer", SearchQueryWriter(client, "model"))
    return client


@pytest.fixture
def search(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(api, "knowledge_base", KnowledgeBase(client, "knowledge-base"))
    return client


def result(text: str, name: str, score: float | None) -> dict:
    return {"content": {"text": text}, "score": score, "location": {"s3Location": {"uri": f"s3://documents/{name}"}}}


def test_search(tables, model, search, send, message_json):
    tables["messages"].put_item(Item=message_json("Сәлем"))
    results = [result("A", "a.pdf", 0.9), result("B", "b.pdf", None), result("C", "c.pdf", 0.5)]
    search.retrieve.return_value = {"retrievalResults": [*results, result("D", "a.pdf", 0.8)]}

    response = send(api.lambda_handler, "POST", PATH, {"conversation_id": "c1", "message": "And this?"})

    assert response == (
        200,
        {
            "search_query": "standalone",
            "passages": [
                {"text": "A", "score": 0.9, "document": "a.pdf"},
                {"text": "B", "score": 0.0, "document": "b.pdf"},
                {"text": "C", "score": 0.5, "document": "c.pdf"},
                {"text": "D", "score": 0.8, "document": "a.pdf"},
            ],
            "documents": ["a.pdf"],
            "token_usage": {
                "input_tokens": 3,
                "output_tokens": 2,
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            },
        },
    )
    prompt = json.loads(model.invoke_model.call_args.kwargs["body"])["messages"][0]["content"]
    assert "Сәлем" in prompt and "And this?" in prompt
    assert search.retrieve.call_args.kwargs["retrievalQuery"] == {"text": "standalone"}


def test_search_works_without_the_history(model, search, send, monkeypatch):
    monkeypatch.setattr(api, "messages", None)
    search.retrieve.return_value = {"retrievalResults": []}
    status, body = send(api.lambda_handler, "POST", PATH, {"conversation_id": "c1", "message": "Hi"})
    assert (status, body["passages"], body["documents"]) == (200, [], [])


@pytest.mark.parametrize("body", ["not json", "[]", '{"message": "Hi"}', '{"conversation_id": "c1"}', None])
def test_invalid_request(send, body):
    status, response = send(api.lambda_handler, "POST", PATH, body)
    assert (status, response["error"]["code"]) == (400, "invalid_request")


def test_client_does_not_see_the_exception(tables, model, send):
    model.invoke_model.side_effect = RuntimeError("internal")
    status, body = send(api.lambda_handler, "POST", PATH, {"conversation_id": "c1", "message": "Hi"})
    assert status == 500
    assert body == {"error": {"code": "internal_error", "message": "An unexpected server error occurred."}}
