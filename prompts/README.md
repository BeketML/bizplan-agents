# Prompts

The agents read their prompts from Amazon Bedrock Prompt Management. These files are neutral starting points. Change them for your company.

For each file, create a prompt with a **chat** template. Copy the first block to the system prompt and the second block to the first user message. Then put the ID of the prompt in the environment variable.

| File | Environment variable | Variables |
|---|---|---|
| [`orchestrator.md`](orchestrator.md) | `ORCHESTRATOR_PROMPT_ID` | `query`, `chat_history` |
| [`consultant.md`](consultant.md) | `CONSULTANT_PROMPT_ID` | `query`, `chat_history` (always empty) |
| [`business_plan.md`](business_plan.md) | `BUSINESS_PLAN_PROMPT_ID` | `query`, `chat_history`, `language` (also in the system prompt) |

The names of the tools in the prompts must not change, because the code uses the same names. The code reads the draft of a prompt, so a change is active immediately.

Two short prompts are in the code: the title of a chat (`chats/titles.py`) and the search query (`knowledge/condense.py`).
