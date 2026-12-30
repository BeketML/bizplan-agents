"""Tests use moto and small fakes. They need no AWS account and no network."""

import json
import os
from pathlib import Path

import boto3
import pytest
from moto import mock_aws  # before the modules with AWS clients, because moto adds its handler at the import

os.environ.update(
    AWS_REGION="eu-central-1",
    AWS_DEFAULT_REGION="eu-central-1",
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    API_URL="https://api.invalid/prod/",
    ADVISOR_PROMPT_ID="advisor-prompt",
    RESEARCHER_PROMPT_ID="researcher-prompt",
    PLANNER_PROMPT_ID="planner-prompt",
    KNOWLEDGE_BASE_ID="knowledge-base",
    PLANS_BUCKET="plans",
    DEFAULT_LANGUAGE="ru",
    CONVERSATIONS_TABLE="conversations",
    MESSAGES_TABLE="messages",
    PLANS_TABLE="plans",
    SECTIONS_TABLE="sections",
    TEMPLATE_BUCKET="template",
    MODEL_ID="model",
    DOCUMENTS_BUCKET="documents",
)

TEMPLATE_FILE = Path(__file__).parent.parent / "templates" / "plan_template.json"
CREATED_AT = "2027-03-01T09:00:00.000Z"


def create_table(name: str, *keys: str, index: str | None = None, index_keys: tuple[str, ...] = ()):
    indexes = {}
    if index:
        projection = {"ProjectionType": "ALL"}
        indexes["GlobalSecondaryIndexes"] = [
            {"IndexName": index, "KeySchema": key_schema(*index_keys), "Projection": projection}
        ]
    return boto3.resource("dynamodb").create_table(
        TableName=name,
        KeySchema=key_schema(*keys),
        AttributeDefinitions=[{"AttributeName": key, "AttributeType": "S"} for key in {*keys, *index_keys}],
        BillingMode="PAY_PER_REQUEST",
        **indexes,
    )


def key_schema(*keys: str) -> list[dict]:
    return [{"AttributeName": key, "KeyType": kind} for key, kind in zip(keys, ("HASH", "RANGE"), strict=False)]


@pytest.fixture
def tables():
    """The four tables with the keys from docs/api.md."""
    with mock_aws():
        yield {
            "conversations": create_table(
                "conversations", "conversation_id", index="by_user", index_keys=("user_id", "updated_at")
            ),
            "messages": create_table("messages", "conversation_id", "message_id"),
            "plans": create_table(
                "plans", "plan_id", index="by_conversation", index_keys=("conversation_id", "created_at")
            ),
            "sections": create_table("sections", "plan_id", "section_id"),
        }


@pytest.fixture
def s3():
    """An S3 client with the buckets for plans and for the template."""
    with mock_aws():
        client = boto3.client("s3")
        for bucket in ("plans", "template"):
            client.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": "eu-central-1"})
        client.put_object(Bucket="template", Key="plan_template.json", Body=TEMPLATE_FILE.read_bytes())
        yield client


@pytest.fixture
def send():
    """Send an API Gateway event to a Lambda handler. Return the status and the JSON body."""

    def send(handler, method: str, path: str, body=None, query: dict | None = None):
        event = {
            "httpMethod": method,
            "path": path,
            "headers": {},
            "multiValueHeaders": {},
            "queryStringParameters": query,
            "multiValueQueryStringParameters": None,
            "requestContext": {},
            "body": body if isinstance(body, str) or body is None else json.dumps(body),
            "isBase64Encoded": False,
        }
        response = handler(event, None)
        return response["statusCode"], json.loads(response["body"]) if response["body"] else None

    return send


class FakeApi:
    """Answers GET requests from a dictionary and records the other requests."""

    def __init__(self, responses: dict | None = None):
        self.responses = responses or {}
        self.writes = []

    def call(self, method, path, **kwargs):
        response = self.responses.get(path)
        if isinstance(response, Exception):
            raise response
        if method == "GET":
            return self.responses[path]
        self.writes.append((method, path, kwargs.get("json")))
        return {"plan_id": "new"}


@pytest.fixture
def fake_api():
    return FakeApi


@pytest.fixture
def message_json():
    """Create a message as the table and the API have it."""

    def create(text: str, role: str = "user", message_id: str = "m1", conversation_id: str = "c1") -> dict:
        return {
            "conversation_id": conversation_id,
            "message_id": message_id,
            "role": role,
            "text": text,
            "metadata": {},
            "created_at": CREATED_AT,
        }

    return create


@pytest.fixture
def section_json():
    """Create a section as the API returns it. Each answer adds one question."""

    def create(number: str, *answers: str | None, **fields) -> dict:
        section = {
            "plan_id": "p1",
            "section_id": f"s{number}",
            "number": number,
            "title": f"Section {number}",
            "questions": [
                {"question_id": f"q{position}", "number": position, "text": f"Q{position}", "answer": answer}
                for position, answer in enumerate(answers, 1)
            ],
            "summary": None,
            "answers_version": 1,
            "created_at": CREATED_AT,
            "updated_at": CREATED_AT,
        }
        return {**section, **fields}

    return create
