# Glossary

The code, the API, the tables, the prompts and the documentation use these words, and only with these meanings.

| Term | Meaning |
|---|---|
| **Conversation** | The messages between one user and the assistant. Its title is `null` until the client saves one |
| **Message** | One text in a conversation. Its role is `user` or `assistant` |
| **History** | The last messages of a conversation as one text, oldest first |
| **Plan** | The business plan that belongs to a conversation. It has 12 sections. If a conversation has more plans, the agent uses the newest one |
| **Plan template** | The sections and questions of each new plan |
| **Section** | One part of a plan, with questions. Its `number`, for example `5.1`, gives its position in the plan |
| **Question** | A question of a section. The text that a user sends to an agent is a message, not a question |
| **Answer** | The text that the user gave for one question. It is `null` until then |
| **Answers version** | A number that increases each time an answer of a section changes. It shows which answers a summary describes |
| **Summary** | The text of a section, written by the model from the answers |
| **Section status** | `open`: a question has no answer. `changed`: all questions have answers, but there is no summary of them. `summarized`: the summary describes the current answers |
| **Complete section** | A section where all questions have answers: `changed` or `summarized` |
| **Next questions** | The questions without an answer in the first open section |
| **Progress** | The part of all questions of a plan that have an answer, in percent |
| **Revision** | The plan as a Markdown text in S3. The revisions of a plan have the numbers 1, 2, 3, and a revision never changes |
| **Document** | A file of the company in the knowledge base. A plan is not a document |
| **Passage** | A part of a document that the search finds |
| **Search query** | The text for the search in the knowledge base. It is clear without the history |
| **Advisor** | The agent that answers normal messages |
| **Researcher** | The agent that answers questions about the company from passages. The advisor uses it as a tool |
| **Planner** | The agent that fills the plan |
| **Plan mode** | The mode of the client in which messages go to the planner |
| **Utility model** | The model for short tasks: titles, language detection and summaries |

## Identifiers

An identifier has the same name everywhere: `conversation_id`, `message_id`, `user_id`, `plan_id`, `section_id`, `question_id`. The IDs of sections and questions come from the plan template and are words, for example `market_analysis` and `competitors`. A question ID is unique in its section.

A section status is not stored. The code calculates it from the answers and the summary, so it cannot be wrong.
