from typing import Literal
from datetime import datetime, timezone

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


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class SignupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=200)


class AuthSessionResponse(BaseModel):
    authenticated: bool
    username: str | None = None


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
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
    )
    phase: str | None = None
    attempt: int | None = None
    passed: bool | None = None


class FileSummary(BaseModel):
    path: str
    size: int


class ArtifactSummary(BaseModel):
    path: str
    size: int


class MessageSummary(BaseModel):
    role: Literal["user", "agent"]
    content: str


class ArtifactDetail(ArtifactSummary):
    content: str


class EventSummary(BaseModel):
    offset: int
    event: AgentEvent


class SessionSummary(BaseModel):
    session_id: str
    created_at: str
    updated_at: str
    message_count: int
    artifact_count: int
    latest_message: str | None = None
    status: AgentStatus = "idle"


class SessionDetail(SessionSummary):
    messages: list[MessageSummary]
    artifacts: list[ArtifactDetail]
    events: list[EventSummary]
    latest_event_offset: int


class SessionsResponse(BaseModel):
    sessions: list[SessionSummary]


class FilesResponse(BaseModel):
    files: list[FileSummary]
