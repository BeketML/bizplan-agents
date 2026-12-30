import pytest

from business_plan_assistant.plans.markdown import DISCLAIMERS, render_plan
from business_plan_assistant.plans.models import Block


@pytest.mark.parametrize("language", ["kk", "ru", "en"])
def test_document(block_record, language):
    records = [block_record("10", ""), block_record("5.1", "a", summary="Summary"), block_record("2", "b", "", "c")]
    assert render_plan([Block.from_record(record) for record in records], language) == (
        "# Block 2\n**Q1**\n\nb\n\n**Q3**\n\nc"
        "\n\n---\n\n# Block 5.1\nSummary"
        "\n\n---\n\n# Block 10"
        f"\n\n---\n\n# Disclaimer\n\n<small>*{DISCLAIMERS[language]}*</small>"
    )
