# Chat and document API

The agents read and write their data through one HTTP API, at `API_BASE_URL`. The clients of the product use the same API to create chats and save messages.

Two Lambdas answer these routes: **chats** (`chats/api.py`) and **documents** (`plans/api.py`).

## Routes in this repository

| Method | Path | Lambda | Agents use it |
|---|---|---|---|
| `POST` | `/chats` | chats | |
| `GET` | `/users/{user_id}/chats` | chats | |
| `GET` | `/chats/search?user_id=&keyword=` | chats | |
| `GET` | `/chats/{chat_id}` | chats | yes |
| `PATCH` | `/chats/{chat_id}` | chats | yes, `doc_progress` |
| `PUT` | `/chats/{chat_id}/title` | chats | |
| `PUT` | `/chats/{chat_id}/progress` | chats | |
| `DELETE` | `/chats/{chat_id}` | chats | |
| `POST` | `/chats/{chat_id}/messages` | chats | |
| `GET` | `/chats/{chat_id}/messages?limit=` | chats | yes |
| `POST` | `/chats/{chat_id}/docs` | documents | yes |
| `GET` | `/chats/{chat_id}/docs` | documents | yes |
| `PUT` | `/docs/{doc_id}` | documents | yes, `last_version` |
| `GET` | `/docs/{doc_id}/questions` | documents | yes |
| `GET` | `/docs/{doc_id}/blocks` | documents | yes |
| `GET` | `/docs/{doc_id}/blocks/{block_id}` | documents | yes |
| `PUT` | `/docs/{doc_id}/blocks/{block_id}` | documents | yes, `summary` |
| `PUT` | `/docs/{doc_id}/blocks/{block_id}/content` | documents | yes |
| `PUT` | `/docs/{doc_id}/blocks/{block_id}/empty` | documents | |

`GET /users/{user_id}/chats` and `GET /chats/{chat_id}/docs` do not return deleted items. Add `?include_deleted=true` to get them. `GET /docs/{doc_id}/blocks` accepts `?status=`.

Numbers that come from DynamoDB are strings in the responses, for example `"doc_progress": "50"`. Decimal fractions are always strings.

### Errors

| Status | Body | Reason |
|---|---|---|
| `400` | `{"error": "Invalid request: ..."}` | The JSON is not valid, or a field is missing or wrong |
| `404` | `{"error": "Chat ... not found"}` | The chat, document, block or question does not exist |
| `500` | `{"error": "An unexpected server error occurred."}` | The details are only in the log |

## Retrieval Lambda

The third Lambda (`knowledge/api.py`) finds parts of the company documents for clients without an agent. It is not a part of the API above, and the agents do not use it. It accepts an HTTP body or a direct invocation with `{"chat_id": "...", "query": "..."}`:

```json
{
  "chunks": ["text of a passage"],
  "source_documents": ["services.pdf"],
  "chat_history": "the first 500 characters of the history",
  "tokens": {"total": 5, "input": 3, "output": 2, "condense_query": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}
}
```

## Routes that are not in this repository

The plan writer also calls these routes. You must provide them in the same API.

| Method | Path | Expected result | If the route does not work |
|---|---|---|---|
| `GET` | `/messages/language?query=&chat_history=` | `{"language_code": "kk"}`, or `ru`, or `en` | The agent uses `DEFAULT_LANGUAGE` |
| `POST` | `/docs/{doc_id}/blocks/{block_id}/summarize` | Writes `summary` and sets `status` to `COMPLETED` | The document contains the questions and answers. After all blocks are filled, each message creates a new version |

## Tables

There is no infrastructure code in this repository. The keys below are inferred from the queries in the Lambdas. All tables except `BLOCKS_TABLE` also have a local index `last_modified_date-index` with the partition key of the table and the sort key `last_modified_date` (number).

| Environment variable | Partition key | Sort key | Global index |
|---|---|---|---|
| `CHATS_TABLE` | `owner_id` | `chat_id` | `chat_id-index` on `chat_id` |
| `MESSAGES_TABLE` | `chat_id` | `message_id` | |
| `DOCS_TABLE` | `chat_id` | `doc_id` | `doc_id-index` on `doc_id` |
| `BLOCKS_TABLE` | `doc_id` | `block_id` | |

The sort key of the messages table is the least certain: the code only writes items and queries the local index. All keys except `last_modified_date` are strings. All indexes must project all attributes.

A document in S3 has the key `{doc_id}/{version}.md`, for example `{doc_id}/v2.md`. A version never changes.

A block has the status `QUEUE`, `IN_PROCESS` or `COMPLETED`. `QUEUE` means that its summary is missing or out of date. Its `content` has this form:

```json
{
  "question_1": {"question": "What is the name of your project?", "answer": "Aral Bakery"},
  "question_2": {"question": "Who is the owner of the project?", "answer": ""}
}
```
