"""The rules of a business plan. These functions do not read or write data."""

from collections.abc import Iterable

from business_plan_assistant.plans.models import Block


def in_plan_order(blocks: Iterable[Block]) -> list[Block]:
    return sorted(blocks, key=lambda block: block.number)


def progress_percent(blocks: Iterable[Block]) -> int | None:
    """Return the part of the questions that have an answer. Return None if there are no questions."""
    questions = [question for block in blocks for question in block.questions]
    if not questions:
        return None
    return 100 * sum(question.is_answered for question in questions) // len(questions)


def next_questions(blocks: Iterable[Block]) -> list[str]:
    """Return the title and the open questions of the first block that is not complete."""
    for block in in_plan_order(blocks):
        questions = [f"{question.id}: {question.text}" for question in block.questions if not question.is_answered]
        if questions:
            return [f"block_id {block.id}: {block.title}", *questions]
    return []
