# API

The agents and the clients read and write their data through one HTTP API. Its address is in `API_URL`. The words are explained in the [glossary](glossary.md).

Three Lambdas answer the routes: **conversations** (`conversations/api.py`), **plans** (`plans/api.py`) and **passages** (`passages/api.py`).

## Rules

- All paths start with `/v1`. Requests and responses are JSON objects, and all names use `snake_case`.
- `POST` returns `201` with the new object. `GET`, `PATCH` and `PUT` return `200` with the current object. `DELETE` returns `204` without a body. The search for passages is also a `POST`, but it creates nothing and returns `200`.
- A missing value is `null`. Numbers are numbers. Times are texts in ISO 8601 and UTC, for example `2027-03-01T09:00:00.000Z`.
- A deleted conversation or plan stays in the table with `"deleted": true`. Lists do not contain it, unless the request has `include_deleted=true`.
- Lists of conversations and messages have pages. `limit` is a number from 1 to 100, and the default is 50. `next_cursor` is `null` on the last page. If it is not `null`, send it as `cursor` to get the next page. Do not build a cursor yourself. The lists of plans and sections are short and always complete.

### Errors

Each error has the same form:

```json
{"error": {"code": "not_found", "message": "Plan p9 not found"}}
```

| Status | Code | Reason |
|---|---|---|
| `400` | `invalid_request` | The JSON is not valid, or a field is missing or wrong |
| `404` | `not_found` | The route, conversation, plan, section or question does not exist |
| `409` | `conflict` | The summary does not describe the current answers, or the section is open |
| `500` | `internal_error` | The details are only in the log |

## Routes

| Method | Path | Lambda | Request | Response |
|---|---|---|---|---|
| `POST` | `/v1/conversations` | conversations | `user_id` | conversation |
| `GET` | `/v1/conversations?user_id=` | conversations | optional: `search`, `include_deleted`, `limit`, `cursor` | `conversations`, `next_cursor` |
| `GET` | `/v1/conversations/{conversation_id}` | conversations | | conversation |
| `PATCH` | `/v1/conversations/{conversation_id}` | conversations | `title` | conversation |
| `DELETE` | `/v1/conversations/{conversation_id}` | conversations | | |
| `POST` | `/v1/conversations/{conversation_id}/messages` | conversations | `role`, `text`, optional: `metadata` | message |
| `GET` | `/v1/conversations/{conversation_id}/messages` | conversations | optional: `limit`, `cursor` | `messages`, `next_cursor` |
| `POST` | `/v1/conversations/{conversation_id}/plans` | plans | optional: `title`, `description` | plan |
| `GET` | `/v1/conversations/{conversation_id}/plans` | plans | optional: `include_deleted` | `plans` |
| `GET` | `/v1/plans/{plan_id}` | plans | | plan |
| `PATCH` | `/v1/plans/{plan_id}` | plans | one or more of `title`, `description`, `latest_revision` | plan |
| `DELETE` | `/v1/plans/{plan_id}` | plans | | |
| `GET` | `/v1/plans/{plan_id}/sections` | plans | optional: `status` | `sections` |
| `GET` | `/v1/plans/{plan_id}/sections/{section_id}` | plans | | section |
| `PUT` | `/v1/plans/{plan_id}/sections/{section_id}/answers/{question_id}` | plans | `answer`: a text. An empty text removes the answer | section |
| `DELETE` | `/v1/plans/{plan_id}/sections/{section_id}/answers` | plans | | |
| `PUT` | `/v1/plans/{plan_id}/sections/{section_id}/summary` | plans | `summary`, `answers_version` | section |
| `POST` | `/v1/passage-searches` | passages | `conversation_id`, `message` | `search_query`, `passages`, `documents`, `token_usage` |

Conversations are sorted by `updated_at`, plans by `created_at` and messages by the time of creation, newest first. `updated_at` changes with the title or the deletion of a conversation, not with a new message. Sections are in the order of the plan. `search` finds a text in the titles and messages, without a difference between capital and small letters.

The routes of plans do not check that the conversation exists, because they use different tables.

**Agents** use these routes: `GET` of a conversation, its messages and its plans, `POST` of a plan, `PATCH` of `latest_revision`, `GET` of sections, and `PUT` of an answer and a summary. They do not save messages and titles. The client does that.

### Next questions

To get the next questions, call `GET /v1/plans/{plan_id}/sections?status=open`. The next questions are the questions of the first section where `answer` is `null`.

### Summary and answers version

The planner writes the summaries. It sends `answers_version` of the section that it read. If an answer changed after that, the API returns `409`, so an old summary is never saved. Each change of an answer increases `answers_version` and removes the summary.

## Objects

### Conversation

| Field | Type | Content |
|---|---|---|
| `conversation_id` | string | |
| `user_id` | string | The owner |
| `title` | string or `null` | `null` until a client saves a title |
| `deleted` | boolean | |
| `created_at`, `updated_at` | string | |

### Message

| Field | Type | Content |
|---|---|---|
| `conversation_id`, `message_id` | string | A message ID starts with the time, so the IDs sort by time |
| `role` | string | `user` or `assistant` |
| `text` | string | |
| `metadata` | object | Any data of the client, for example the channel. The default is `{}` |
| `created_at` | string | |

### Plan

| Field | Type | Content |
|---|---|---|
| `plan_id`, `conversation_id` | string | |
| `title`, `description` | string | The defaults are `Business plan` and an empty text |
| `latest_revision` | integer or `null` | `null` until there is a revision |
| `progress_percent` | integer | The API calculates it from the answers. It is not in the table |
| `deleted` | boolean | |
| `created_at`, `updated_at` | string | |

### Section

```json
{
  "plan_id": "7d0f",
  "section_id": "production_program",
  "number": "5.1",
  "title": "Production program",
  "status": "open",
  "questions": [
    {"question_id": "products", "number": 1, "text": "What will you produce?", "answer": "Bread"},
    {"question_id": "volumes", "number": 2, "text": "What are the units and the production volumes?", "answer": null}
  ],
  "summary": null,
  "answers_version": 1,
  "created_at": "2027-03-01T09:00:00.000Z",
  "updated_at": "2027-03-01T09:05:00.000Z"
}
```

`status` is `open`, `changed` or `summarized`. The API calculates it from the answers and the summary.

### Search for passages

This route is for clients without an agent, and the agents do not use it. It writes a search query from the message and the last 5 messages of the conversation.

```json
{
  "search_query": "delivery conditions for bread",
  "passages": [{"text": "text of a passage", "score": 0.82, "document": "services.pdf"}],
  "documents": ["services.pdf"],
  "token_usage": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
}
```

`documents` contains each document that has a passage with a score of more than 0.5.

## Tables

There is no infrastructure code in this repository. Create the tables with these keys. All keys are strings.

| Environment variable | Partition key | Sort key | Global index |
|---|---|---|---|
| `CONVERSATIONS_TABLE` | `conversation_id` | | `by_user`: `user_id`, `updated_at` |
| `MESSAGES_TABLE` | `conversation_id` | `message_id` | |
| `PLANS_TABLE` | `plan_id` | | `by_conversation`: `conversation_id`, `created_at` |
| `SECTIONS_TABLE` | `plan_id` | `section_id` | |

The indexes must project all attributes. The items have the fields of the objects above, with these differences:

- A plan item does not have `progress_percent`, and a section item does not have `status`.
- `questions` in a section item is a map, so that one request can change one answer: `{"products": {"number": 1, "text": "What will you produce?", "answer": "Bread"}}`.

## S3 objects

| Environment variable | Key | Content |
|---|---|---|
| `PLANS_BUCKET` | `plans/{plan_id}/revisions/{revision}.md` | A revision of a plan, for example `plans/7d0f/revisions/2.md`. It never changes |
| `TEMPLATE_BUCKET` | `TEMPLATE_KEY` | The plan template. Its form is the form of [`plan_template.json`](../templates/plan_template.json) |
| `DOCUMENTS_BUCKET` | | The documents of the company, which the knowledge base reads |
