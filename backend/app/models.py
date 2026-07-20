from typing import Literal

from pydantic import BaseModel, Field


AgentStatus = Literal[
    "idle",
    "clarifying",
    "planning",
    "generating",
    "testing",
    "fixing",
    "done",
    "blocked",
    "error",
]

EventType = Literal["status", "log", "agent_message", "code_output", "error"]


class CreateSessionResponse(BaseModel):
    session_id: str
    status: Literal["created"]


class MessageRequest(BaseModel):
    message: str = Field(min_length=1)


class MessageResponse(BaseModel):
    session_id: str
    accepted: bool


class AgentEvent(BaseModel):
    type: EventType
    value: str | None = None
    message: str | None = None
    path: str | None = None
    content: str | None = None


class FileSummary(BaseModel):
    path: str
    size: int


class ArtifactSummary(BaseModel):
    path: str
    size: int


class FilesResponse(BaseModel):
    files: list[FileSummary]
