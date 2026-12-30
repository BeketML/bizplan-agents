"""Lambda with the routes of documents, blocks and answers. The handler is `lambda_handler`."""

from typing import Any

from business_plan_assistant.plans.models import BlockStatus
from business_plan_assistant.plans.repository import BlockRepository, DocumentRepository, new_document_id
from business_plan_assistant.plans.rules import next_questions
from business_plan_assistant.plans.template import load_template
from business_plan_assistant.platform.dynamodb import open_table
from business_plan_assistant.platform.http_api import create_api, flag, read_body

UPDATABLE_FIELDS = ("doc_name", "description", "s3_uri", "last_version", "deleted", "progress")

api = create_api(cors_max_age=300)
documents = DocumentRepository(open_table("DOCS_TABLE"))
blocks = BlockRepository(open_table("BLOCKS_TABLE"))


def lambda_handler(event: dict, context: Any) -> dict:
    return api.resolve(event, context)


@api.post("/chats/<chat_id>/docs")
def create_document(chat_id: str):
    body = read_body(api)
    doc_id = new_document_id()
    # The blocks come first. If this fails, the chat has no document and the next request tries again.
    created = blocks.create_all(doc_id, load_template())
    document = documents.add(
        doc_id,
        chat_id,
        doc_name=body.get("doc_name", "New Business Plan"),
        description=body.get("description", ""),
        s3_uri=body.get("s3_uri", ""),
    )
    return {**document.record, "created_blocks": [block.record for block in created]}, 201


@api.get("/chats/<chat_id>/docs")
def list_documents(chat_id: str):
    return {"docs": [document.record for document in documents.of_chat(chat_id, flag(api, "include_deleted"))]}


@api.put("/docs/<doc_id>")
def update_document(doc_id: str):
    body = read_body(api)
    if not documents.update(doc_id, {name: body.get(name) for name in UPDATABLE_FIELDS}):
        return {"error": f"Document {doc_id} not found"}, 404
    return {"message": f"Document {doc_id} updated successfully"}


@api.get("/docs/<doc_id>/questions")
def list_next_questions(doc_id: str):
    return {"questions": next_questions(blocks.of_document(doc_id))}


@api.get("/docs/<doc_id>/blocks")
def list_blocks(doc_id: str):
    status = api.current_event.get_query_string_value("status")
    return {"blocks": [block.record for block in blocks.of_document(doc_id) if not status or block.status == status]}


@api.get("/docs/<doc_id>/blocks/<block_id>")
def get_block(doc_id: str, block_id: str):
    block = blocks.find(doc_id, block_id)
    return {"block": block.record} if block else _block_not_found(block_id)


@api.put("/docs/<doc_id>/blocks/<block_id>")
def update_block(doc_id: str, block_id: str):
    body = read_body(api)
    if not blocks.update(doc_id, block_id, body.get("content"), body.get("status"), body.get("summary")):
        return _block_not_found(block_id)
    return {"message": f"Block {block_id} updated successfully"}


@api.put("/docs/<doc_id>/blocks/<block_id>/content")
def save_answer(doc_id: str, block_id: str):
    body = read_body(api)
    question_id = body.get("question_id")
    if not question_id or "answer" not in body:
        raise ValueError("question_id and answer are required")
    if not blocks.save_answer(doc_id, block_id, question_id, body["answer"]):
        return {"error": f"Question {question_id} of block {block_id} not found"}, 404
    return {"message": f"Block {block_id} updated successfully"}


@api.put("/docs/<doc_id>/blocks/<block_id>/empty")
def empty_block(doc_id: str, block_id: str):
    content = next((block.content for block in load_template() if block.id == block_id), None)
    if content is None or not blocks.update(doc_id, block_id, content, BlockStatus.QUEUE.value, summary=""):
        return _block_not_found(block_id)
    return {"message": f"Block {block_id} emptied successfully"}


def _block_not_found(block_id: str):
    return {"error": f"Block {block_id} not found"}, 404
