# Prompts

The agents read their prompts from Amazon Bedrock Prompt Management. These files are neutral starting points. Change them for your company.

For each file, create a prompt with a **chat** template. Copy the first block to the system prompt and the second block to the first user message. Then put the ID of the prompt in the environment variable.

| File | Environment variable | Variables |
|---|---|---|
| [`advisor.md`](advisor.md) | `ADVISOR_PROMPT_ID` | `message`, `history` |
| [`researcher.md`](researcher.md) | `RESEARCHER_PROMPT_ID` | `message` |
| [`planner.md`](planner.md) | `PLANNER_PROMPT_ID` | `message`, `history`, `language` (also in the system prompt) |

The code fills the variables in the user message. In the system prompt, it fills only `language` of the planner.

The names of the tools in the prompts must not change, because the code uses the same names. If you change the sections in [`plan_template.json`](../templates/plan_template.json), also change `<plan>` in `planner.md`. The code reads the draft of a prompt, so a change is active immediately.

Four short prompts are in the code: the title of a conversation (`agents/runtime/titles.py`), the language of a message (`agents/planner/language.py`), the summary of a section (`agents/planner/summaries.py`) and the search query (`passages/search_query.py`).
