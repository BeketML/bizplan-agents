from unittest.mock import MagicMock

from business_plan_assistant.agents.prompts import Prompt, PromptStore, render


def test_prompt_comes_from_the_first_variant():
    client = MagicMock()
    chat = {"system": [{"text": "system"}], "messages": [{"content": [{"text": "user"}]}]}
    client.get_prompt.return_value = {"variants": [{"templateConfiguration": {"chat": chat}}]}
    assert PromptStore(client).get("p1") == Prompt("system", "user")
    client.get_prompt.assert_called_once_with(promptIdentifier="p1")


def test_render_fills_both_forms_one_time():
    text = render('{{query}} {language} {"json": 1} {other}', query="{language}", language="en")
    assert text == '{language} en {"json": 1} {other}'
