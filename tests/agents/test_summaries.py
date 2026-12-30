from bizplan.agents.planner import summaries
from bizplan.agents.planner.summaries import SummaryWriter
from bizplan.plans.models import Section


def test_summary_is_written_from_the_answers(monkeypatch, section_json):
    prompts = []

    def generate(model, system_prompt, prompt, output_type):
        prompts.append(prompt)
        return output_type(summary="We bake {bread}.")

    monkeypatch.setattr(summaries, "generate", generate)
    section = Section.from_json(section_json("5.1", "Bread", "{100}"))
    assert SummaryWriter("model").write(section) == "We bake {bread}."
    assert prompts == [
        '<section title="Section 5.1">\nQuestion: Q1\nAnswer: Bread\n\nQuestion: Q2\nAnswer: {100}\n</section>'
    ]
