"""The events that the agents send to the client. Each event has a `type`."""

from typing import Any, Literal

from pydantic import BaseModel


class ConversationTitle(BaseModel):
    """A title for a new conversation. The client saves it."""

    type: Literal["conversation_title"] = "conversation_title"
    title: str


class ModelChunk(BaseModel):
    """A part of the answer, in the format of the Bedrock Converse stream."""

    type: Literal["model_chunk"] = "model_chunk"
    chunk: dict[str, Any]


class ModelMessage(BaseModel):
    """A complete message of the model, also with tool calls and results, in the format of Bedrock Converse."""

    type: Literal["model_message"] = "model_message"
    message: dict[str, Any]


class PlanProgress(BaseModel):
    type: Literal["plan_progress"] = "plan_progress"
    plan_id: str
    complete_sections: int
    total_sections: int
    progress_percent: int


class RevisionStarted(BaseModel):
    type: Literal["revision_started"] = "revision_started"
    plan_id: str


class RevisionCreated(BaseModel):
    type: Literal["revision_created"] = "revision_created"
    plan_id: str
    revision: int


class RequestFailed(BaseModel):
    """The last event of a request that failed."""

    type: Literal["error"] = "error"
    code: Literal["invalid_request", "internal_error"]
    message: str


Event = ConversationTitle | ModelChunk | ModelMessage | PlanProgress | RevisionStarted | RevisionCreated | RequestFailed
