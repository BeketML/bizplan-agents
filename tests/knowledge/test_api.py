import io
import json
from unittest.mock import MagicMock

import pytest

from business_plan_assistant.knowledge import api
from business_plan_assistant.knowledge.condense import QueryCondenser
from business_plan_assistant.knowledge.search import KnowledgeBase


@pytest.fixture
def model(monkeypatch):
    client = MagicMock()
    answer = {"content": [{"text": "standalone"}], "usage": {"input_tokens": 3, "output_tokens": 2}}
    client.invoke_model.return_value = {"body": io.BytesIO(json.dumps(answer).encode())}
    monkeypatch.setattr(api, "condenser", QueryCondenser(client, "model"))
    return client


@pytest.fixture
def search(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(api, "knowledge_base", KnowledgeBase(client, "knowledge-base"))
    return client


def result(text: str, name: str, score: float | None) -> dict:
    return {"content": {"text": text}, "score": score, "location": {"s3Location": {"uri": f"s3://sources/{name}"}}}


def test_retrieval(tables, model, search):
    tables["messages"].put_item(
        Item={
            "chat_id": "c1",
            "message_id": "m1",
            "last_modified_date": 1,
            "is_user": True,
            "content": json.dumps({"text": "Сәлем"}),
        }
    )
    search.retrieve.return_value = {
        "retrievalResults": [result("A", "a.pdf", 0.9), result("B", "b.pdf", None), result("C", "c.pdf", 0.5)]
    }

    response = api.lambda_handler({"chat_id": "c1", "query": "And this?"}, None)

    assert response["statusCode"] == 200
    assert response["headers"]["Access-Control-Allow-Origin"] == "*"
    assert json.loads(response["body"]) == {
        "chunks": ["A", "B", "C"],
        "source_documents": ["a.pdf"],
        "chat_history": "[USER]\nСәлем\n",
        "tokens": {
            "total": 5,
            "input": 3,
            "output": 2,
            "condense_query": {
                "input_tokens": 3,
                "output_tokens": 2,
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            },
        },
    }
    prompt = json.loads(model.invoke_model.call_args.kwargs["body"])["messages"][0]["content"]
    assert "Сәлем" in prompt and "And this?" in prompt
    assert search.retrieve.call_args.kwargs["retrievalQuery"] == {"text": "standalone"}


def test_retrieval_works_without_the_history(model, search, monkeypatch):
    monkeypatch.setattr(api, "messages", None)
    search.retrieve.return_value = {"retrievalResults": []}
    response = api.lambda_handler({"body": '{"chat_id": "c1", "query": "Hi"}'}, None)
    body = json.loads(response["body"])
    assert (response["statusCode"], body["chunks"], body["chat_history"]) == (200, [], "")


@pytest.mark.parametrize("body", ["not json", "[]", '{"query": "Hi"}', '{"chat_id": "c1"}', None])
def test_invalid_request(body):
    assert api.lambda_handler({"body": body}, None)["statusCode"] == 400


def test_client_does_not_see_the_exception(tables, model):
    model.invoke_model.side_effect = RuntimeError("internal")
    response = api.lambda_handler({"chat_id": "c1", "query": "Hi"}, None)
    assert response["statusCode"] == 500
    assert "internal" not in response["body"]
