import json
from pathlib import Path

import pytest

from bizplan.plans.models import Section
from bizplan.plans.rules import in_plan_order, next_section, progress_percent


@pytest.fixture
def section(section_json):
    return lambda *args, **fields: Section.from_json(section_json(*args, **fields))


def test_sections_are_in_the_order_of_the_plan(section):
    sections = [section(number) for number in ("10", "5.2", "1", "5.10", "5.1")]
    assert [item.number for item in in_plan_order(sections)] == ["1", "5.1", "5.2", "5.10", "10"]


def test_progress(section):
    sections = [section("1", "a", "b"), section("2", None, None)]
    assert progress_percent(sections) == 50
    assert progress_percent(sections[:1]) == 100
    assert progress_percent([section("1", "a", None, None)]) == 33
    assert progress_percent([]) == 0


def test_status_comes_from_the_answers_and_the_summary(section):
    assert section("1", "a", None).status == "open"
    assert section("1", "a", None, summary="Text").status == "open"
    assert section("1", "a", "b").status == "changed"
    assert section("1", "a", "b", summary="Text").status == "summarized"
    assert section("1").status == "open"


def test_next_section_is_the_first_open_section(section):
    sections = [section("2", "yes"), section("5.1", "yes", None), section("10", None)]
    assert next_section(sections) == sections[1]
    assert next_section(sections[:1]) is None


def test_template_has_the_expected_sections():
    path = Path(__file__).parents[2] / "templates" / "plan_template.json"
    sections = json.loads(path.read_text(encoding="utf-8"))["sections"]
    numbers = [section["number"] for section in sections]
    assert numbers == ["1", "2", "3", "4", "5.1", "5.2", "5.3", "6", "7", "8", "9", "10"]
    assert len({section["section_id"] for section in sections}) == 12
    assert sum(len(section["questions"]) for section in sections) == 42
    for section in sections:
        questions = section["questions"]
        assert questions and all(question["text"] for question in questions)
        assert len({question["question_id"] for question in questions}) == len(questions)
