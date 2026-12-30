"""The rules of a plan. These functions do not read or write data."""

from collections.abc import Iterable

from bizplan.plans.models import Section, SectionStatus


def in_plan_order(sections: Iterable[Section]) -> list[Section]:
    return sorted(sections, key=lambda section: [int(part) for part in section.number.split(".")])


def progress_percent(sections: Iterable[Section]) -> int:
    """Return the part of the questions that have an answer."""
    questions = [question for section in sections for question in section.questions]
    if not questions:
        return 0
    return 100 * sum(bool(question.answer) for question in questions) // len(questions)


def next_section(sections: Iterable[Section]) -> Section | None:
    """Return the first open section. The sections must be in the order of the plan."""
    return next((section for section in sections if section.status == SectionStatus.OPEN), None)
