# Bizplan Agents

**A multi-agent assistant that answers questions from company documents and helps a user to write a business plan step by step.** It answers in Kazakh, Russian and English.

[![CI](https://github.com/BeketML/bizplan-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/BeketML/bizplan-agents/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Amazon Bedrock AgentCore](https://img.shields.io/badge/Amazon%20Bedrock-AgentCore-FF9900)
![Strands Agents](https://img.shields.io/badge/Strands-Agents-232F3E)

- **Answers from documents.** The researcher searches an Amazon Bedrock knowledge base and answers from the passages that it finds.
- **A plan in small steps.** The plan has 12 sections with questions. The planner finds the question that a message answers, saves the answer and asks the next questions.
- **Answers stay.** They are in DynamoDB, so the user can stop and continue in the same conversation.
- **A finished text.** When all sections are complete, or when the user asks, the planner writes the plan as Markdown to S3. Each text is a new revision.

## Example

This dialogue is an illustration. "Aral Bakery" is a fictional company, and the text is not a recorded answer.

```text
User   I want to open Aral Bakery, a small bakery in Kostanay. We start in March 2027.

Agent  I saved the name of the project, the industry and the start date.
       Changed section: 1. Project summary
       Next questions:
       - Who is the owner of the project?
       - What problems does the project solve?
       - What is the goal of the project?

User   Show me the result.

Agent  Revision 1 is ready. Sections without answers are still empty.
```

## Architecture

```mermaid
flowchart LR
    Client([Client])

    subgraph AgentCore["Amazon Bedrock AgentCore"]
        Advisor -- "tool" --> Researcher
        Advisor -- "tool" --> PlanMode["Instruction: open<br/>the plan mode"]
        Planner
    end

    subgraph API["API Gateway"]
        Conversations["conversations Lambda"]
        Plans["plans Lambda"]
        Passages["passages Lambda"]
    end

    KB[("Bedrock knowledge base")]
    DB[("DynamoDB")]
    S3[("S3 revisions")]

    Client -- "message" --> Advisor
    Client -- "message in the plan mode" --> Planner
    Client -- "conversations, messages, titles" --> Conversations
    Client -- "search without an agent" --> Passages
    Researcher --> KB
    Passages --> KB
    Advisor -- "history" --> Conversations
    Planner -- "history" --> Conversations
    Planner -- "answers, summaries" --> Plans
    Planner -- "revisions" --> S3
    Conversations --> DB
    Plans --> DB
    Passages -- "history" --> DB
```

There are two deployed agents, and the client selects one:

- The **advisor** receives normal messages. It sends a message about the company to the **researcher**, which is an agent in the same process. For a message about a business plan, it tells the user how to open the plan mode. It does not call the planner.
- The **planner** receives the messages in the plan mode.

After each answer, the planner checks the plan:

```mermaid
flowchart TD
    Answer["The answer is complete"] --> Asked{"Did the agent call<br/>create_revision?"}
    Asked -- yes --> Event["Send revision_created"]
    Asked -- no --> Progress["Send plan_progress"]
    Progress --> Full{"Are all sections complete?"}
    Full -- no --> Background["Summarize the changed<br/>sections in the background"]
    Full -- yes --> Changed{"Did a section change?"}
    Changed -- no --> Done["Nothing to do"]
    Changed -- yes --> Summary["Summarize the changed sections"] --> Save["Save a new revision in S3"] --> Event
```

A section is `open` while a question has no answer, `changed` when it is complete but has no summary, and `summarized` when the summary describes the current answers. A new answer removes the summary. If a section has no summary, the revision contains its questions and answers.

## Structure

The code is in groups by subject. A group has its models, its storage, its Lambda and the client that the agents use. The [glossary](docs/glossary.md) explains the words.

```text
src/
  advisor.py, planner.py   entry points for AgentCore
  bizplan/
    agents/
      advisor/     advisor, researcher, explanation of the plan mode
      planner/     planner, its tools, work on one plan, summaries, language detection
      runtime/     models, prompts, events, titles
    conversations/ conversations, messages, history, search, Lambda
    plans/         sections and questions, rules, Markdown, revisions in S3, Lambda
    passages/      knowledge base, search query, Lambda
    core/          settings, DynamoDB helpers, HTTP API and HTTP client
prompts/           texts for Bedrock Prompt Management
templates/         the sections and questions of a new plan
clients/           Streamlit client for development
docs/              glossary, API, tables, traces
tests/             the same folders as in the source
```

The rules of a plan ([`plans/rules.py`](src/bizplan/plans/rules.py)) and the text of a revision ([`plans/markdown.py`](src/bizplan/plans/markdown.py)) are functions without AWS calls. The entry points are directly in `src/` because AgentCore starts a file as a module of the folder that contains it.

## Request and events

Both agents accept the same JSON. `conversation_id` is optional. Without it, the agent has no history and the planner has no plan:

```json
{"message": "What services do you offer?", "conversation_id": "3f1c"}
```

The response is a stream of server-sent events. Each event has a `type` ([`events.py`](src/bizplan/agents/runtime/events.py)):

| Type | Other fields | Meaning |
|---|---|---|
| `conversation_title` | `title` | A title for a new conversation. The client saves it |
| `model_chunk` | `chunk` | A part of the answer, in the format of the Bedrock Converse stream |
| `model_message` | `message` | A complete message of the model, also with tool calls and results |
| `plan_progress` | `plan_id`, `complete_sections`, `total_sections`, `progress_percent` | The state of the plan after the answer |
| `revision_started` | `plan_id` | All sections are complete, and the planner writes a revision |
| `revision_created` | `plan_id`, `revision` | The revision is in S3 with the key `plans/{plan_id}/revisions/{revision}.md` |
| `error` | `code`, `message` | The request failed. The code is `invalid_request` or `internal_error` |

The agents only read the messages of a conversation. The client saves the messages of the user and the answers with `POST /v1/conversations/{conversation_id}/messages`, and the title with `PATCH /v1/conversations/{conversation_id}`. Save the message of the user before you call the agent. All routes and tables: [`docs/api.md`](docs/api.md).

## Configuration

A program stops at the start if a required variable is missing. All variables of the agents: [`src/.env.example`](src/.env.example).

| Variable | Used by | Default |
|---|---|---|
| `API_URL` | both agents | required, without `/v1` |
| `ADVISOR_PROMPT_ID`, `RESEARCHER_PROMPT_ID`, `KNOWLEDGE_BASE_ID` | advisor | required |
| `PLANNER_PROMPT_ID`, `PLANS_BUCKET` | planner | required |
| `DEFAULT_LANGUAGE` | planner | `ru` |
| `MODEL_ID` | both agents | Claude Sonnet 4, EU inference profile |
| `UTILITY_MODEL_ID` | both agents, for titles, language detection and summaries | `MODEL_ID` |
| `THINKING_TOKENS`, `MAX_OUTPUT_TOKENS`, `HISTORY_LIMIT` | both agents | `2048`, `4096`, `8` |
| `CONVERSATIONS_TABLE`, `MESSAGES_TABLE` | conversations Lambda | required |
| `PLANS_TABLE`, `SECTIONS_TABLE` | plans Lambda | required |
| `TEMPLATE_BUCKET` | plans Lambda | required to create a plan |
| `TEMPLATE_KEY` | plans Lambda | `plan_template.json` |
| `MODEL_ID`, `KNOWLEDGE_BASE_ID`, `DOCUMENTS_BUCKET`, `MESSAGES_TABLE` | passages Lambda | required |

## Deployment

There is no infrastructure code. You create the AWS resources yourself: a Bedrock knowledge base, access to the model, three [prompts](prompts/README.md), four DynamoDB [tables](docs/api.md#tables), an S3 bucket for revisions, an S3 bucket for the plan template, and an API Gateway REST API. The API needs a proxy integration to one Lambda for each path in the [table of routes](docs/api.md#routes).

**Lambdas.** All three use the same package. Only the handler and the variables are different:

```bash
pip install -r requirements-lambda.txt -t build/lambda
cp -r src/bizplan build/lambda/
(cd build/lambda && zip -qr ../lambda.zip . -x '*__pycache__*')
aws s3 cp templates/plan_template.json s3://your-template-bucket/
```

| Lambda | Handler |
|---|---|
| conversations | `bizplan.conversations.api.lambda_handler` |
| plans | `bizplan.plans.api.lambda_handler` |
| passages | `bizplan.passages.api.lambda_handler` |

**Agents.** Run the commands in `src/`, so that the image contains the entry points, the package and `requirements.txt`:

```bash
pip install bedrock-agentcore-starter-toolkit==0.3.15
cd src
agentcore configure --entrypoint advisor.py --name advisor --deployment-type container
agentcore configure --entrypoint planner.py --name planner --deployment-type container
agentcore deploy --agent advisor --env API_URL=https://... --env ADVISOR_PROMPT_ID=...
agentcore deploy --agent planner --env API_URL=https://... --env PLANNER_PROMPT_ID=...
```

Add an `--env` option for each required variable. The first command creates `.bedrock_agentcore.yaml` with your account ID, and Git ignores this file. The role of the agents needs access to the model, the prompts, the knowledge base and the bucket for revisions. For traces, see [`docs/observability.md`](docs/observability.md).

## Development

```bash
pip install -r requirements-dev.txt
pytest                # moto and fakes, no AWS account necessary
ruff check . && ruff format --check .
```

To run one agent locally, you need AWS credentials and the resources above:

```bash
cd src
cp .env.example .env                       # set the values
set -a; source .env; set +a
python advisor.py                          # http://localhost:8080/invocations

# in another terminal, from the root of the repository
pip install -r clients/requirements.txt
streamlit run clients/streamlit_app.py
```

## Limitations

- **No access control in the code.** The API trusts `user_id` and the IDs in the path, and the agents send no credentials to it. Do not make the API or the agents public without an authorizer that checks the owner of a conversation and a plan.
- The API does not return the text of a revision. The client reads it from S3.
- A Lambda response has a maximum of 6 MB. Use a smaller `limit` for conversations with very long messages.
- The search reads all messages of a user for each page. It is slow for users with many long conversations.
- If a summary fails, the section stays `changed`. The revision then contains its answers, and the next message tries again and creates a new revision.
- If two requests create a revision at the same time, both revisions stay, but `latest_revision` can point to the older one.
- The titles of the sections stay in the language of the plan template.
- The agents use the draft of a prompt, not a fixed version.
- Answers and summaries depend on the model and the documents. There is no evaluation set.

This version of the code was not deployed. The tests use moto and fakes, so the complete flow with AWS and the deployment commands are not verified.
