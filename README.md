# Business Plan Assistant

**A multi-agent assistant that answers questions from company documents and helps a user to write a business plan step by step.** It answers in Kazakh, Russian and English.

[![CI](https://github.com/BeketML/business-plan-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/BeketML/business-plan-assistant/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Amazon Bedrock AgentCore](https://img.shields.io/badge/Amazon%20Bedrock-AgentCore-FF9900)
![Strands Agents](https://img.shields.io/badge/Strands-Agents-232F3E)

- **Answers from documents.** The consultant searches an Amazon Bedrock knowledge base and answers from the parts that it finds.
- **A plan in small steps.** The plan has 12 blocks with questions. The agent finds the question that a message answers, saves the answer and asks the next questions.
- **Progress stays.** The answers are in DynamoDB, so the user can stop and continue in the same chat.
- **A document at the end.** When all blocks are filled, or when the user asks, the agent writes a Markdown document to S3. Each document is a new version.

## Example

This dialogue is an illustration. "Aral Bakery" is a fictional company, and the text is not a recorded answer.

```text
User   I want to open Aral Bakery, a small bakery in Kostanay. We start in March 2027.

Agent  I saved the name of the project, the industry and the start date.
       Changed block: 1. Project summary
       Next questions:
       - Who is the owner of the project?
       - What problems does the project solve?
       - What is the goal of the project?

User   Show me the document.

Agent  The document is ready. Sections without answers are still empty.
```

## Architecture

```mermaid
flowchart LR
    Client([Client])

    subgraph AgentCore["Amazon Bedrock AgentCore"]
        Orchestrator -- "tool" --> Consultant
        Orchestrator -- "tool" --> Navigation["Instruction: open<br/>the business plan mode"]
        Writer["Plan writer"]
    end

    subgraph API["Chat and document API"]
        Chats["chats Lambda"]
        Documents["documents Lambda"]
        External["language and summary routes<br/>(not in this repository)"]
    end

    KB[("Bedrock knowledge base")]
    DB[("DynamoDB")]
    S3[("S3 documents")]

    Client -- "question" --> Orchestrator
    Client -- "business plan mode" --> Writer
    Client -- "chats, messages, titles" --> Chats
    Consultant --> KB
    Orchestrator -- "history" --> Chats
    Writer -- "history, progress" --> Chats
    Writer -- "answers" --> Documents
    Writer --> External
    Writer --> S3
    Chats --> DB
    Documents --> DB
```

There are two deployed agents, and the client selects one:

- The **orchestrator** receives normal questions. It sends a question about the company to the consultant, which is an agent in the same process. For a question about a business plan, it tells the user how to open the business plan mode. It does not call the plan writer.
- The **plan writer** receives the messages in the business plan mode.

After each answer, the plan writer updates the plan:

```mermaid
flowchart TD
    Answer["The answer is complete"] --> Asked{"Did the agent call<br/>generate_document?"}
    Asked -- yes --> Event["Send document_generated"]
    Asked -- no --> Progress["Calculate and save the progress"]
    Progress --> Full{"Are all blocks filled?"}
    Full -- no --> Background["Summarize the changed<br/>complete blocks in the background"]
    Full -- yes --> Changed{"Did a block change?"}
    Changed -- no --> Done["Nothing to do"]
    Changed -- yes --> Summary["Summarize the changed blocks"] --> Save["Save a new version in S3"] --> Event
```

A changed answer sets its block to `QUEUE` and removes the old summary. If a block has no summary, the document contains its questions and answers.

## Structure

The code is in groups by subject. Each group has its models, its storage, its Lambda and the client that the agents use.

```text
src/
  orchestrator.py, business_plan.py   entry points for AgentCore
  business_plan_assistant/
    agents/      orchestrator, consultant, plan writer, their tools, prompts and the event stream
    plans/       blocks and questions, rules, Markdown, versions in S3, documents Lambda
    chats/       chats, messages, search, titles, chats Lambda
    knowledge/   search in the knowledge base, retrieval Lambda
    platform/    settings, DynamoDB helpers, HTTP API and HTTP client
prompts/         texts for Bedrock Prompt Management
templates/       the questions of the business plan
clients/         Streamlit client for development
docs/            API, tables, traces
tests/           the same folders as in the source
```

The rules of the plan ([`plans/rules.py`](src/business_plan_assistant/plans/rules.py)) and the text of the document ([`plans/markdown.py`](src/business_plan_assistant/plans/markdown.py)) are functions without AWS calls. The entry points are directly in `src/` because AgentCore starts a file as a module of the folder that contains it.

## Request and response

Both agents accept the same JSON:

```json
{"prompt": "What services do you offer?", "chat_id": "optional"}
```

The response is a stream of server-sent events:

| Event | Content |
|---|---|
| `{"title": "..."}` | A title for a new chat. The client saves it |
| `{"event": {...}}` | A chunk from the model, in the format of the Bedrock Converse API |
| `{"message": {...}}` | A complete message, also with tool calls and results |
| `{"type": "status", "content": "..."}` | Progress of the plan |
| `{"type": "document_generated", "content": "...", "doc_id": "...", "version": "v2"}` | A new document. Its S3 key is `{doc_id}/{version}.md` |
| `{"error": "..."}` | The request failed |

The agents only read the messages of a chat. The client must save the messages of the user and the answers with `POST /chats/{chat_id}/messages`. All routes and tables: [`docs/api.md`](docs/api.md).

## Configuration

A program stops at the start if a required variable is missing. All variables of the agents: [`src/.env.example`](src/.env.example).

| Variable | Used by | Default |
|---|---|---|
| `API_BASE_URL` | both agents | required |
| `ORCHESTRATOR_PROMPT_ID`, `CONSULTANT_PROMPT_ID`, `KNOWLEDGE_BASE_ID` | orchestrator | required |
| `BUSINESS_PLAN_PROMPT_ID`, `DOCUMENTS_BUCKET` | plan writer | required |
| `DEFAULT_LANGUAGE` | plan writer | `ru` |
| `MODEL_ID`, `TITLE_MODEL_ID` | both agents | Claude Sonnet 4, EU inference profile |
| `CHATS_TABLE`, `MESSAGES_TABLE` | chats Lambda | required |
| `DOCS_TABLE`, `BLOCKS_TABLE` | documents Lambda | required |
| `TEMPLATES_BUCKET` | documents Lambda | required to create a document or empty a block |
| `TEMPLATE_KEY` | documents Lambda | `business_plan_template.json` |
| `MODEL_ID`, `KNOWLEDGE_BASE_ID`, `SOURCE_BUCKET_NAME`, `MESSAGES_TABLE` | retrieval Lambda | required |

## Deployment

There is no infrastructure code. You create the AWS resources yourself: a Bedrock knowledge base, access to the model, three [prompts](prompts/README.md), four DynamoDB [tables](docs/api.md#tables), an S3 bucket for documents, an S3 bucket for the template, an API Gateway REST API with a proxy integration to the chats and documents Lambdas, and the two [routes that are not in this repository](docs/api.md#routes-that-are-not-in-this-repository).

**Lambdas.** All three use the same package. Only the handler and the variables are different:

```bash
pip install -r requirements-lambda.txt -t build/lambda
cp -r src/business_plan_assistant build/lambda/
(cd build/lambda && zip -qr ../lambda.zip . -x '*__pycache__*')
aws s3 cp templates/business_plan_template.json s3://your-templates-bucket/
```

| Lambda | Handler |
|---|---|
| chats | `business_plan_assistant.chats.api.lambda_handler` |
| documents | `business_plan_assistant.plans.api.lambda_handler` |
| retrieval | `business_plan_assistant.knowledge.api.lambda_handler` |

**Agents.** Run the commands in `src/`, so that the image contains the entry points, the package and `requirements.txt`:

```bash
pip install bedrock-agentcore-starter-toolkit==0.3.15
cd src
agentcore configure --entrypoint orchestrator.py --name orchestrator --deployment-type container
agentcore configure --entrypoint business_plan.py --name business_plan --deployment-type container
agentcore deploy --agent orchestrator --env API_BASE_URL=https://... --env ORCHESTRATOR_PROMPT_ID=...
agentcore deploy --agent business_plan --env API_BASE_URL=https://... --env BUSINESS_PLAN_PROMPT_ID=...
```

Add an `--env` option for each required variable. The first command creates `.bedrock_agentcore.yaml` with your account ID, and Git ignores this file. The role of the agents needs access to the model, the prompts, the knowledge base and the documents bucket. For traces, see [`docs/observability.md`](docs/observability.md).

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
python orchestrator.py                     # http://localhost:8080/invocations

# in another terminal, from the root of the repository
pip install -r clients/requirements.txt
streamlit run clients/streamlit_app.py
```

## Limitations

- **No access control in the code.** The API trusts `user_id` and `chat_id` from the request, and the agents send no credentials to it. Do not make the API or the agents public without an authorizer that checks the owner of a chat.
- The language and summary routes are not in this repository. [`docs/api.md`](docs/api.md#routes-that-are-not-in-this-repository) shows what happens without them.
- `GET /chats/{chat_id}/messages` without `limit` returns all messages. A Lambda response has a maximum of 6 MB, so use `limit` for long chats.
- The search reads all messages of a user. It is slow for users with many long chats.
- If two requests save a document at the same time, both versions stay, but `last_version` can point to the older one.
- The titles of blocks in the document stay in the language of the template.
- The agents use the draft of a prompt, not a fixed version.
- Answers depend on the model and the documents. There is no evaluation set.

This version of the code was not deployed. The tests use moto and fakes, so the complete flow with AWS, the deployment commands and the table keys are not verified.
