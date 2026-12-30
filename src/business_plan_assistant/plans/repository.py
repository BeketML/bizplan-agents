"""Business plans and their blocks in DynamoDB."""

import uuid
from collections.abc import Iterable
from typing import Any

from boto3.dynamodb.conditions import Key

from business_plan_assistant.plans.models import Block, BlockStatus, PlanDocument
from business_plan_assistant.plans.rules import in_plan_order
from business_plan_assistant.plans.template import TemplateBlock
from business_plan_assistant.platform.dynamodb import query_items, set_fields, timestamp, update_existing


class BlockRepository:
    """A block ID, such as 5.1, is the same in each document. Thus, each method also needs the document ID."""

    def __init__(self, table):
        self._table = table

    def create_all(self, doc_id: str, template: Iterable[TemplateBlock]) -> list[Block]:
        now = timestamp()
        records = [
            {
                "doc_id": doc_id,
                "block_id": block.id,
                "block_title": block.title,
                "content": block.content,
                "status": BlockStatus.QUEUE.value,
                "summary": "",
                "created_date": now,
                "last_modified_date": now,
            }
            for block in template
        ]
        with self._table.batch_writer() as batch:
            for record in records:
                batch.put_item(Item=record)
        return [Block.from_record(record) for record in records]

    def of_document(self, doc_id: str) -> list[Block]:
        """Return the blocks in the order of the plan."""
        # The agent reads the blocks immediately after it saves an answer, so an old copy is not enough.
        items = query_items(self._table, KeyConditionExpression=Key("doc_id").eq(doc_id), ConsistentRead=True)
        return in_plan_order(map(Block.from_record, items))

    def find(self, doc_id: str, block_id: str) -> Block | None:
        record = self._table.get_item(Key=_key(doc_id, block_id)).get("Item")
        return Block.from_record(record) if record else None

    def update(self, doc_id: str, block_id: str, content: Any = None, status: Any = None, summary: Any = None) -> bool:
        """Set the fields that are not None. Return False if the block does not exist."""
        if status is not None and status not in list(BlockStatus):
            raise ValueError(f"status must be one of {', '.join(BlockStatus)}")
        fields = {"content": content, "status": status, "summary": summary}
        return set_fields(self._table, _key(doc_id, block_id), fields)

    def save_answer(self, doc_id: str, block_id: str, question_id: str, answer: Any) -> bool:
        """Save one answer. The block goes back to QUEUE, because its summary is out of date.

        Return False if the question does not exist.
        """
        return update_existing(
            self._table,
            Key=_key(doc_id, block_id),
            UpdateExpression="SET #content.#question.#answer = :answer, #summary = :summary, "
            "#status = :status, #modified = :modified",
            ConditionExpression="attribute_exists(#content.#question)",
            ExpressionAttributeNames={
                "#content": "content",
                "#question": question_id,
                "#answer": "answer",
                "#summary": "summary",
                "#status": "status",
                "#modified": "last_modified_date",
            },
            ExpressionAttributeValues={
                ":answer": answer,
                ":summary": "",
                ":status": BlockStatus.QUEUE.value,
                ":modified": timestamp(),
            },
        )


class DocumentRepository:
    def __init__(self, table):
        self._table = table

    def add(self, doc_id: str, chat_id: str, doc_name: Any, description: Any, s3_uri: Any) -> PlanDocument:
        now = timestamp()
        record = {
            "doc_id": doc_id,
            "chat_id": chat_id,
            "doc_name": doc_name,
            "description": description,
            "s3_uri": s3_uri,
            "created_date": now,
            "last_modified_date": now,
            "last_version": 0,
            "deleted": False,
            "progress": 0,
        }
        self._table.put_item(Item=record)
        return PlanDocument.from_record(record)

    def of_chat(self, chat_id: str, include_deleted: bool = False) -> list[PlanDocument]:
        """Return the documents of a chat, newest first."""
        items = query_items(
            self._table,
            IndexName="last_modified_date-index",
            KeyConditionExpression=Key("chat_id").eq(chat_id),
            ScanIndexForward=False,
        )
        documents = map(PlanDocument.from_record, items)
        return [document for document in documents if include_deleted or not document.deleted]

    def update(self, doc_id: str, fields: dict[str, Any]) -> bool:
        """Set the fields that are not None. Return False if the document does not exist."""
        items = query_items(self._table, IndexName="doc_id-index", KeyConditionExpression=Key("doc_id").eq(doc_id))
        record = next(items, None)
        if not record:
            return False
        return set_fields(self._table, {"chat_id": record["chat_id"], "doc_id": doc_id}, fields)


def new_document_id() -> str:
    return uuid.uuid4().hex


def _key(doc_id: str, block_id: str) -> dict[str, str]:
    return {"doc_id": doc_id, "block_id": block_id}
