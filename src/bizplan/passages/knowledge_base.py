"""Search in the documents of the company: an Amazon Bedrock knowledge base."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Passage:
    text: str
    score: float
    document_uri: str  # the S3 URI of the document, or an empty string


class KnowledgeBase:
    def __init__(self, bedrock_agent_runtime, knowledge_base_id: str):
        self._client = bedrock_agent_runtime
        self._id = knowledge_base_id

    def search(self, search_query: str) -> list[Passage]:
        response = self._client.retrieve(
            knowledgeBaseId=self._id,
            retrievalQuery={"text": search_query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": 7, "overrideSearchType": "HYBRID"}
            },
        )
        return [
            Passage(
                text=result.get("content", {}).get("text", ""),
                score=result.get("score") or 0.0,
                document_uri=result.get("location", {}).get("s3Location", {}).get("uri", ""),
            )
            for result in response.get("retrievalResults", [])
        ]
