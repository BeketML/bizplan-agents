"""Business plans as the agent sees them, through the API."""

from urllib.parse import quote

from business_plan_assistant.plans.models import Block
from business_plan_assistant.platform.api_client import ApiClient


class PlanClient:
    def __init__(self, api: ApiClient):
        self._api = api

    def open(self, chat_id: str) -> str:
        """Return the ID of the newest document of the chat, or create a document."""
        documents = self._api.call("GET", f"/chats/{chat_id}/docs").get("docs") or []
        document = documents[0] if documents else self._api.call("POST", f"/chats/{chat_id}/docs", json={})
        return document["doc_id"]

    def save_version(self, doc_id: str, version: str) -> None:
        self._api.call("PUT", f"/docs/{doc_id}", json={"last_version": version})

    def next_questions(self, doc_id: str) -> list[str]:
        return self._api.call("GET", f"/docs/{doc_id}/questions").get("questions") or []

    def blocks(self, doc_id: str) -> list[Block]:
        records = self._api.call("GET", f"/docs/{doc_id}/blocks").get("blocks") or []
        return [Block.from_record(record) for record in records]

    def block(self, doc_id: str, block_id: str) -> Block:
        return Block.from_record(self._api.call("GET", _block_path(doc_id, block_id))["block"])

    def save_answer(self, doc_id: str, block_id: str, question_id: str, answer: str) -> None:
        body = {"question_id": question_id, "answer": answer}
        self._api.call("PUT", f"{_block_path(doc_id, block_id)}/content", json=body)

    def clear_summary(self, doc_id: str, block_id: str) -> None:
        self._api.call("PUT", _block_path(doc_id, block_id), json={"summary": ""})

    def summarize(self, doc_id: str, block_id: str) -> None:
        """Ask for a new summary. This route is not in this repository, see docs/api.md."""
        self._api.call("POST", f"{_block_path(doc_id, block_id)}/summarize", timeout=30)


def _block_path(doc_id: str, block_id: str) -> str:
    # The model gives the block ID, so it must not change the path.
    return f"/docs/{doc_id}/blocks/{quote(str(block_id), safe='')}"
