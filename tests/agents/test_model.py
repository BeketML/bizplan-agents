from types import SimpleNamespace

from pydantic import BaseModel
from strands.tools.executors import SequentialToolExecutor

from bizplan.agents.runtime import model
from bizplan.agents.runtime.model import create_agent, create_model, generate
from bizplan.core.settings import AgentSettings


def test_tools_run_one_after_another():
    agent = create_agent(create_model(AgentSettings.from_env()), "system", [])
    assert isinstance(agent.tool_executor, SequentialToolExecutor)


def test_generate_returns_the_structured_output(monkeypatch):
    class Output(BaseModel):
        text: str

    def fake_agent(model, system_prompt, callback_handler):
        def answer(prompt, structured_output_model):
            text = f"{model}, {system_prompt}, {prompt}"
            return SimpleNamespace(structured_output=structured_output_model(text=text))

        return answer

    monkeypatch.setattr(model, "Agent", fake_agent)
    assert generate("model", "system", "prompt", Output) == Output(text="model, system, prompt")
