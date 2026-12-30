import json
from pathlib import Path

from business_plan_assistant.plans.models import Block
from business_plan_assistant.plans.rules import in_plan_order, next_questions, progress_percent


def test_blocks_are_in_the_order_of_the_plan(block_record):
    blocks = [Block.from_record(block_record(block_id)) for block_id in ("10", "5.2", "1", "5.1")]
    assert [block.id for block in in_plan_order(blocks)] == ["1", "5.1", "5.2", "10"]


def test_progress(block_record):
    blocks = [Block.from_record(block_record("1", "a", "b")), Block.from_record(block_record("2", "", None))]
    assert progress_percent(blocks) == 50
    assert progress_percent(blocks[:1]) == 100
    assert progress_percent([Block.from_record(block_record("1", "a", "", ""))]) == 33
    assert progress_percent([]) is None


def test_block_without_questions_is_not_complete(block_record):
    assert not Block.from_record(block_record("1")).is_complete
    assert not Block.from_record(block_record("1", content=None)).is_complete
    assert not Block.from_record(block_record("1", content="text")).is_complete


def test_next_questions_come_from_the_first_incomplete_block(block_record):
    records = [block_record("10", ""), block_record("5.1", "yes", ""), block_record("2", "yes")]
    blocks = [Block.from_record(record) for record in records]
    assert next_questions(blocks) == ["block_id 5.1: Block 5.1", "question_2: Q2"]
    assert next_questions(blocks[2:]) == []


def test_template_has_the_expected_blocks():
    path = Path(__file__).parents[2] / "templates" / "business_plan_template.json"
    blocks = json.loads(path.read_text(encoding="utf-8"))["blocks"]
    assert [block["block_id"] for block in blocks] == [
        "1",
        "2",
        "3",
        "4",
        "5.1",
        "5.2",
        "5.3",
        "6",
        "7",
        "8",
        "9",
        "10",
    ]
    assert sum(len(block["content"]) for block in blocks) == 42
    assert all(item["question"] and item["answer"] == "" for block in blocks for item in block["content"].values())
