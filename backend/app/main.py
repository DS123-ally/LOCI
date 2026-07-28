from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, Response as FastAPIResponse, StreamingResponse

from .agent.loop import AgentLoop
from .auth import (
    AuthUser,
    authenticate_credentials,
    clear_auth_cookie,
    create_user,
    current_user_or_none,
    get_current_user,
    issue_auth_cookie,
)
from .config import get_settings
from .events import EventStore
from .models import (
    AuthSessionResponse,
    CreateSessionResponse,
    FilesResponse,
    LoginRequest,
    MessageRequest,
    MessageResponse,
    SessionDetail,
    SignupRequest,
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


@app.post("/api/auth/login", response_model=AuthSessionResponse)
def login(request: LoginRequest, response: Response) -> AuthSessionResponse:
    if not authenticate_credentials(request.username, request.password, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    issue_auth_cookie(response, request.username, settings)
    return AuthSessionResponse(authenticated=True, username=request.username)


@app.post("/api/auth/signup", response_model=AuthSessionResponse)
def signup(request: SignupRequest, response: Response) -> AuthSessionResponse:
    create_user(request.username, request.password, settings)
    issue_auth_cookie(response, request.username, settings)
    return AuthSessionResponse(authenticated=True, username=request.username)


@app.post("/api/auth/logout", response_model=AuthSessionResponse)
def logout(response: Response) -> AuthSessionResponse:
    clear_auth_cookie(response, settings)
    return AuthSessionResponse(authenticated=False)


@app.get("/api/auth/session", response_model=AuthSessionResponse)
def auth_session(user: AuthUser | None = Depends(current_user_or_none)) -> AuthSessionResponse:
    if user is None:
        return AuthSessionResponse(authenticated=False)
    return AuthSessionResponse(authenticated=True, username=user.username)


@app.post("/api/sessions", response_model=CreateSessionResponse)
def create_session(_: AuthUser = Depends(get_current_user)) -> CreateSessionResponse:
    session_id = session_manager.create()
    seed_session_events(session_manager, session_id)
    return CreateSessionResponse(session_id=session_id, status="created")


@app.get("/api/sessions", response_model=SessionsResponse)
def list_sessions(_: AuthUser = Depends(get_current_user)) -> SessionsResponse:
    return SessionsResponse(sessions=session_manager.list_sessions())


@app.get("/api/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: str,
    _: AuthUser = Depends(get_current_user),
) -> SessionDetail:
    return session_manager.get_session_detail(session_id)


@app.post("/api/sessions/{session_id}/messages", response_model=MessageResponse)
async def send_message(
    session_id: str,
    request: MessageRequest,
    background_tasks: BackgroundTasks,
    _: AuthUser = Depends(get_current_user),
) -> MessageResponse:
    session_manager.add_message(session_id, "user", request.message.strip())
    background_tasks.add_task(run_agent, session_id, request.message.strip())
    return MessageResponse(session_id=session_id, accepted=True)


@app.get("/api/sessions/{session_id}/events")
async def stream_events(
    session_id: str,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    _: AuthUser = Depends(get_current_user),
) -> StreamingResponse:
    session_manager.ensure(session_id)
    event_store = EventStore(session_manager.events_path(session_id))
    offset = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    return StreamingResponse(event_store.stream(offset), media_type="text/event-stream")


@app.get("/api/sessions/{session_id}/files", response_model=FilesResponse)
def list_files(
    session_id: str,
    _: AuthUser = Depends(get_current_user),
) -> FilesResponse:
    return FilesResponse(files=session_manager.list_files(session_id))


@app.get("/api/sessions/{session_id}/files/{file_path:path}")
def read_file(
    session_id: str,
    file_path: str,
    _: AuthUser = Depends(get_current_user),
) -> PlainTextResponse:
    return PlainTextResponse(session_manager.read_file(session_id, file_path))


@app.get("/api/sessions/{session_id}/preview/{file_path:path}", response_model=None)
def preview_file(
    session_id: str,
    file_path: str,
    _: AuthUser = Depends(get_current_user),
) -> FastAPIResponse:
    content = session_manager.read_file(session_id, file_path)
    if file_path.lower().endswith((".html", ".htm")):
        return HTMLResponse(content)
    suffix = Path(file_path).suffix.lower()
    return FastAPIResponse(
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
