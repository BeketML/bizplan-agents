from pathlib import Path
from unittest.mock import MagicMock

import pytest

from bizplan.agents.runtime.prompts import Prompt, PromptStore, render


def test_prompt_comes_from_the_first_variant():
    client = MagicMock()
    chat = {"system": [{"text": "system"}], "messages": [{"content": [{"text": "user"}]}]}
    client.get_prompt.return_value = {"variants": [{"templateConfiguration": {"chat": chat}}]}
    assert PromptStore(client).get("p1") == Prompt("system", "user")
    client.get_prompt.assert_called_once_with(promptIdentifier="p1")


def test_render_fills_both_forms_one_time():
    text = render('{{message}} {language} {"json": 1} {other}', message="{language}", language="en")
    assert text == '{language} en {"json": 1} {other}'


@pytest.mark.parametrize(
    ("name", "variables"),
    [
        ("advisor", {"message": "", "history": ""}),
        ("researcher", {"message": ""}),
        ("planner", {"message": "", "history": "", "language": ""}),
    ],
)
def test_prompt_files_use_only_known_variables(name, variables):
    path = Path(__file__).parents[2] / "prompts" / f"{name}.md"
    assert "{{" not in render(path.read_text(encoding="utf-8"), **variables)
