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
    API_BASE_URL="https://api.invalid/prod/",
    ORCHESTRATOR_PROMPT_ID="orchestrator-prompt",
    CONSULTANT_PROMPT_ID="consultant-prompt",
    BUSINESS_PLAN_PROMPT_ID="business-plan-prompt",
    KNOWLEDGE_BASE_ID="knowledge-base",
    DOCUMENTS_BUCKET="documents",
    DEFAULT_LANGUAGE="ru",
    CHATS_TABLE="chats",
    MESSAGES_TABLE="messages",
    DOCS_TABLE="docs",
    BLOCKS_TABLE="blocks",
    TEMPLATES_BUCKET="templates",
    MODEL_ID="model",
    SOURCE_BUCKET_NAME="sources",
)

TEMPLATE_FILE = Path(__file__).parent.parent / "templates" / "business_plan_template.json"


def create_table(name: str, hash_key: str, range_key: str, by_date: bool = True, global_index: str | None = None):
    types = {hash_key: "S", range_key: "S"}
    indexes = {}
    if by_date:
        types["last_modified_date"] = "N"
        indexes["LocalSecondaryIndexes"] = [index("last_modified_date-index", hash_key, "last_modified_date")]
    if global_index:
        indexes["GlobalSecondaryIndexes"] = [index(f"{global_index}-index", global_index)]
    return boto3.resource("dynamodb").create_table(
        TableName=name,
        KeySchema=key_schema(hash_key, range_key),
        AttributeDefinitions=[{"AttributeName": key, "AttributeType": kind} for key, kind in types.items()],
        BillingMode="PAY_PER_REQUEST",
        **indexes,
    )


def key_schema(*keys: str) -> list[dict]:
    return [{"AttributeName": key, "KeyType": kind} for key, kind in zip(keys, ("HASH", "RANGE"), strict=False)]


def index(name: str, *keys: str) -> dict:
    return {"IndexName": name, "KeySchema": key_schema(*keys), "Projection": {"ProjectionType": "ALL"}}


@pytest.fixture
def tables():
    """The four tables with the keys from docs/api.md."""
    with mock_aws():
        yield {
            "chats": create_table("chats", "owner_id", "chat_id", global_index="chat_id"),
            "messages": create_table("messages", "chat_id", "message_id"),
            "docs": create_table("docs", "chat_id", "doc_id", global_index="doc_id"),
            "blocks": create_table("blocks", "doc_id", "block_id", by_date=False),
        }


@pytest.fixture
def s3():
    """An S3 client with the buckets for documents and templates."""
    with mock_aws():
        client = boto3.client("s3")
        for bucket in ("documents", "templates"):
            client.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": "eu-central-1"})
        client.put_object(Bucket="templates", Key="business_plan_template.json", Body=TEMPLATE_FILE.read_bytes())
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
        return response["statusCode"], json.loads(response["body"])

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
        return {"doc_id": "new"}


@pytest.fixture
def fake_api():
    return FakeApi


@pytest.fixture
def block_record():
    """Create the stored item of a block. Each answer adds one question."""

    def create(block_id: str, *answers: str, **fields) -> dict:
        content = {
            f"question_{number}": {"question": f"Q{number}", "answer": answer}
            for number, answer in enumerate(answers, 1)
        }
        record = {"block_id": block_id, "block_title": f"Block {block_id}", "content": content, "status": "QUEUE"}
        return {**record, **fields}

    return create
