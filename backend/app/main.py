from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, StreamingResponse

from .agent.loop import AgentLoop
from .config import get_settings
from .events import EventStore
from .models import (
    CreateSessionResponse,
    FilesResponse,
    MessageRequest,
    MessageResponse,
    SessionDetail,
    SessionsResponse,
)
from .ollama_client import OllamaClient
from .sessions import SessionManager, seed_session_events


PREVIEW_MEDIA_TYPES = {
    ".css": "text/css",
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".txt": "text/plain",
}

settings = get_settings()
session_manager = SessionManager(settings)
ollama_client = OllamaClient(settings)

app = FastAPI(title="Loci Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


@app.post("/api/sessions", response_model=CreateSessionResponse)
def create_session() -> CreateSessionResponse:
    session_id = session_manager.create()
    seed_session_events(session_manager, session_id)
    return CreateSessionResponse(session_id=session_id, status="created")


@app.get("/api/sessions", response_model=SessionsResponse)
def list_sessions() -> SessionsResponse:
    return SessionsResponse(sessions=session_manager.list_sessions())


@app.get("/api/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str) -> SessionDetail:
    return session_manager.get_session_detail(session_id)


@app.post("/api/sessions/{session_id}/messages", response_model=MessageResponse)
async def send_message(
    session_id: str,
    request: MessageRequest,
    background_tasks: BackgroundTasks,
) -> MessageResponse:
    session_manager.add_message(session_id, "user", request.message.strip())
    background_tasks.add_task(run_agent, session_id, request.message.strip())
    return MessageResponse(session_id=session_id, accepted=True)


@app.get("/api/sessions/{session_id}/events")
async def stream_events(
    session_id: str,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    session_manager.ensure(session_id)
    event_store = EventStore(session_manager.events_path(session_id))
    offset = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    return StreamingResponse(event_store.stream(offset), media_type="text/event-stream")


@app.get("/api/sessions/{session_id}/files", response_model=FilesResponse)
def list_files(session_id: str) -> FilesResponse:
    return FilesResponse(files=session_manager.list_files(session_id))


@app.get("/api/sessions/{session_id}/files/{file_path:path}")
def read_file(session_id: str, file_path: str) -> PlainTextResponse:
    return PlainTextResponse(session_manager.read_file(session_id, file_path))


@app.get("/api/sessions/{session_id}/preview/{file_path:path}", response_model=None)
def preview_file(session_id: str, file_path: str) -> Response:
    content = session_manager.read_file(session_id, file_path)
    if file_path.lower().endswith((".html", ".htm")):
        return HTMLResponse(content)
    suffix = Path(file_path).suffix.lower()
    return Response(
        content=content,
        media_type=PREVIEW_MEDIA_TYPES.get(suffix, "text/plain"),
    )


async def run_agent(session_id: str, message: str) -> None:
    event_store = EventStore(session_manager.events_path(session_id))
    agent_loop = AgentLoop(
        session_manager=session_manager,
        event_store=event_store,
        ollama_client=ollama_client,
    )
    await agent_loop.run(session_id, message)
