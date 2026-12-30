import pytest

from business_plan_assistant.plans import api
from business_plan_assistant.plans.template import load_template


@pytest.fixture
def call(tables, s3, send):
    load_template.cache_clear()
    return lambda *args, **kwargs: send(api.lambda_handler, *args, **kwargs)


@pytest.fixture
def doc_id(call) -> str:
    return call("POST", "/chats/c1/docs", {})[1]["doc_id"]


def test_new_document_has_the_questions_of_the_template(call, tables):
    status, document = call("POST", "/chats/c1/docs", {})
    assert status == 201
    assert len(document["created_blocks"]) == 12
    first = document["created_blocks"][0]
    assert (first["block_id"], first["status"], first["summary"]) == ("1", "QUEUE", "")
    assert first["content"]["question_1"] == {"question": "What is the name of your project?", "answer": ""}

    _, body = call("GET", "/chats/c1/docs")
    assert [item["doc_id"] for item in body["docs"]] == [document["doc_id"]]
    assert body["docs"][0]["doc_name"] == "New Business Plan"
    assert body["docs"][0]["last_version"] == "0"


def test_document_is_not_created_without_the_template(call, s3, tables):
    s3.delete_object(Bucket="templates", Key="business_plan_template.json")
    assert call("POST", "/chats/c1/docs", {}) == (500, {"error": "An unexpected server error occurred."})
    assert tables["docs"].scan()["Items"] == []


def test_update_a_document(call, doc_id):
    assert call("PUT", f"/docs/{doc_id}", {"last_version": "v2", "unknown": 1})[0] == 200
    _, body = call("GET", "/chats/c1/docs")
    assert body["docs"][0]["last_version"] == "v2"
    assert "unknown" not in body["docs"][0]

    assert call("PUT", f"/docs/{doc_id}", {"deleted": True})[0] == 200
    assert call("GET", "/chats/c1/docs") == (200, {"docs": []})
    assert len(call("GET", "/chats/c1/docs", query={"include_deleted": "true"})[1]["docs"]) == 1
    assert call("PUT", "/docs/d9", {"deleted": True}) == (404, {"error": "Document d9 not found"})


def test_blocks_are_in_the_order_of_the_plan(call, doc_id):
    _, body = call("GET", f"/docs/{doc_id}/blocks")
    ids = [block["block_id"] for block in body["blocks"]]
    assert ids == ["1", "2", "3", "4", "5.1", "5.2", "5.3", "6", "7", "8", "9", "10"]


def test_answer_puts_the_block_back_in_the_queue(call, doc_id):
    block = f"/docs/{doc_id}/blocks/5.1"
    assert call("PUT", block, {"summary": "old", "status": "COMPLETED"})[0] == 200
    _, body = call("GET", f"/docs/{doc_id}/blocks", query={"status": "COMPLETED"})
    assert [item["block_id"] for item in body["blocks"]] == ["5.1"]

    answer = {"question_id": "question_1", "answer": "Bread"}
    assert call("PUT", f"{block}/content", answer) == (200, {"message": "Block 5.1 updated successfully"})
    _, body = call("GET", block)
    assert body["block"]["content"]["question_1"]["answer"] == "Bread"
    assert body["block"]["content"]["question_2"]["answer"] == ""
    assert (body["block"]["status"], body["block"]["summary"]) == ("QUEUE", "")


def test_answer_can_be_a_decimal_fraction(call, doc_id):
    path = f"/docs/{doc_id}/blocks/8"
    assert call("PUT", f"{path}/content", {"question_id": "question_1", "answer": 0.1})[0] == 200
    assert call("GET", path)[1]["block"]["content"]["question_1"]["answer"] == "0.1"


def test_empty_block_restores_the_template(call, doc_id):
    block = f"/docs/{doc_id}/blocks/2"
    call("PUT", f"{block}/content", {"question_id": "question_1", "answer": "Bread"})
    assert call("PUT", f"{block}/empty") == (200, {"message": "Block 2 emptied successfully"})
    content = call("GET", block)[1]["block"]["content"]
    assert len(content) == 3
    assert all(item["answer"] == "" for item in content.values())


def test_next_questions(call, doc_id):
    questions = call("GET", f"/docs/{doc_id}/questions")[1]["questions"]
    assert questions[:2] == ["block_id 1: 1. PROJECT SUMMARY", "question_1: What is the name of your project?"]
    assert len(questions) == 8
    assert call("GET", "/docs/d9/questions") == (200, {"questions": []})


def test_errors(call, doc_id):
    path = f"/docs/{doc_id}/blocks"
    not_found = (404, {"error": "Block 99 not found"})
    assert call("GET", f"{path}/99") == not_found
    assert call("PUT", f"{path}/99", {"summary": ""}) == not_found
    assert call("PUT", f"{path}/99/empty") == not_found
    assert call("PUT", "/docs/d9/blocks/2/empty") == (404, {"error": "Block 2 not found"})
    assert call("PUT", f"{path}/1", {"status": "DONE"}) == (
        400,
        {"error": "Invalid request: status must be one of QUEUE, IN_PROCESS, COMPLETED"},
    )
    assert call("PUT", f"{path}/1/content", {"answer": "Bread"})[0] == 400
    assert call("PUT", f"{path}/1/content", {"question_id": "question_99", "answer": "Bread"}) == (
        404,
        {"error": "Question question_99 of block 1 not found"},
    )
