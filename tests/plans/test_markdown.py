import pytest

from bizplan.plans.markdown import DISCLAIMERS, write_markdown
from bizplan.plans.models import Section


@pytest.mark.parametrize("language", ["kk", "ru", "en"])
def test_markdown(section_json, language):
    sections = [
        section_json("2", "b", None, "c"),
        section_json("5.1", "a", summary="Summary"),
        section_json("10", None),
    ]
    assert write_markdown([Section.from_json(section) for section in sections], language) == (
        "# 2. Section 2\n\n**Q1**\n\nb\n\n**Q3**\n\nc"
        "\n\n---\n\n# 5.1. Section 5.1\n\nSummary"
        "\n\n---\n\n# 10. Section 10"
        f"\n\n---\n\n# Disclaimer\n\n<small>*{DISCLAIMERS[language]}*</small>"
    )
