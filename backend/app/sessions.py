import json
import secrets
from pathlib import Path
from datetime import datetime, timezone

from fastapi import HTTPException

from .config import Settings
from .events import EventStore
from .models import (
    AgentEvent,
    ArtifactDetail,
    ArtifactSummary,
    EventSummary,
    FileSummary,
    MessageSummary,
    SessionDetail,
    SessionSummary,
)


class SessionManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def create(self) -> str:
        session_id = self._new_session_id()
        session_dir = self.session_dir(session_id)
        workspace = self.workspace_dir(session_id)

        workspace.mkdir(parents=True, exist_ok=False)
        self._write_json(session_dir / "messages.json", [])
        self._write_json(session_dir / "artifacts.json", [])
        (session_dir / "events.jsonl").write_text("", encoding="utf-8")
        return session_id

    def ensure(self, session_id: str) -> Path:
        session_dir = self.session_dir(session_id)
        if not session_dir.exists() or not self.workspace_dir(session_id).exists():
            raise HTTPException(status_code=404, detail="Session not found.")
        return session_dir

    def list_sessions(self) -> list[SessionSummary]:
        if not self.settings.sessions_root.exists():
            return []

        sessions = [
            self._session_summary(path.name)
            for path in self.settings.sessions_root.iterdir()
            if path.is_dir() and self._valid_session_id(path.name)
        ]
        return sorted(sessions, key=lambda item: item.updated_at, reverse=True)

    def get_session_detail(self, session_id: str) -> SessionDetail:
        summary = self._session_summary(session_id)
        session_dir = self.ensure(session_id)
        messages = [
            MessageSummary(**message)
            for message in self._read_json(session_dir / "messages.json", [])
            if isinstance(message, dict)
        ]
        events, latest_event_offset = EventStore(self.events_path(session_id)).read_from(0)
        artifacts = [
            ArtifactDetail(
                path=artifact.path,
                size=artifact.size,
                content=self.read_file(session_id, artifact.path),
            )
            for artifact in self._read_artifacts(session_id)
        ]
        return SessionDetail(
            **summary.model_dump(),
            messages=messages,
            artifacts=artifacts,
            events=[
                EventSummary(offset=stored_event.offset, event=stored_event.event)
                for stored_event in events
            ],
            latest_event_offset=latest_event_offset,
        )

    def session_dir(self, session_id: str) -> Path:
        if not self._valid_session_id(session_id):
            raise HTTPException(status_code=400, detail="Invalid session id.")
        return self.settings.sessions_root / session_id

    def workspace_dir(self, session_id: str) -> Path:
        return self.session_dir(session_id) / "workspace"

    def events_path(self, session_id: str) -> Path:
        return self.session_dir(session_id) / "events.jsonl"

    def add_message(self, session_id: str, role: str, content: str) -> None:
        self.ensure(session_id)
        messages_path = self.session_dir(session_id) / "messages.json"
        messages = json.loads(messages_path.read_text(encoding="utf-8"))
        messages.append({"role": role, "content": content})
        self._write_json(messages_path, messages)

    def list_files(self, session_id: str) -> list[FileSummary]:
        workspace = self.workspace_dir(session_id)
        self.ensure(session_id)
        files: list[FileSummary] = []
        for path in workspace.rglob("*"):
            if path.is_file():
                files.append(
                    FileSummary(
                        path=path.relative_to(workspace).as_posix(),
                        size=path.stat().st_size,
                    ),
                )
        return sorted(files, key=lambda item: item.path)

    def read_file(self, session_id: str, file_path: str) -> str:
        workspace = self.workspace_dir(session_id)
        self.ensure(session_id)
        target = self.safe_workspace_path(workspace, file_path)
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="File not found.")
        if target.stat().st_size > self.settings.max_file_size_bytes:
            raise HTTPException(status_code=413, detail="File is too large.")
        return target.read_text(encoding="utf-8")

    def write_workspace_file(
        self,
        session_id: str,
        file_path: str,
        content: str,
    ) -> FileSummary:
        workspace = self.workspace_dir(session_id)
        self.ensure(session_id)
        encoded_content = content.encode("utf-8")
        if len(encoded_content) > self.settings.max_file_size_bytes:
            raise HTTPException(status_code=413, detail=f"File is too large: {file_path}")

        target = self.safe_workspace_path(workspace, file_path)
        current_size = self._workspace_size(workspace)
        existing_size = target.stat().st_size if target.exists() and target.is_file() else 0
        projected_size = current_size - existing_size + len(encoded_content)
        if projected_size > self.settings.max_workspace_size_bytes:
            raise HTTPException(status_code=413, detail="Workspace size limit exceeded.")

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

        summary = FileSummary(
            path=target.relative_to(workspace).as_posix(),
            size=target.stat().st_size,
        )
        self._record_artifact(session_id, summary)
        return summary

    def safe_workspace_path(self, workspace: Path, file_path: str) -> Path:
        raw_path = Path(file_path)
        if raw_path.is_absolute() or ".." in raw_path.parts:
            raise HTTPException(status_code=400, detail="Unsafe file path.")

        target = (workspace / raw_path).resolve()
        workspace_root = workspace.resolve()
        if workspace_root != target and workspace_root not in target.parents:
            raise HTTPException(status_code=400, detail="Unsafe file path.")
        return target

    def _new_session_id(self) -> str:
        while True:
            token = secrets.token_urlsafe(8).replace("-", "").replace("_", "")
            session_id = f"{self.settings.session_prefix}_{token[:10]}"
            if not self.session_dir(session_id).exists():
                return session_id

    def _valid_session_id(self, session_id: str) -> bool:
        prefix = f"{self.settings.session_prefix}_"
        suffix = session_id.removeprefix(prefix)
        return session_id.startswith(prefix) and suffix.isalnum()

    def _write_json(self, path: Path, value: object) -> None:
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")

    def _read_json(self, path: Path, fallback: object) -> object:
        if not path.is_file():
            return fallback
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return fallback

    def _workspace_size(self, workspace: Path) -> int:
        return sum(path.stat().st_size for path in workspace.rglob("*") if path.is_file())

    def _record_artifact(self, session_id: str, summary: FileSummary) -> None:
        artifacts_path = self.session_dir(session_id) / "artifacts.json"
        artifacts = self._read_json(artifacts_path, [])
        if not isinstance(artifacts, list):
            artifacts = []
        artifact = ArtifactSummary(path=summary.path, size=summary.size).model_dump()
        artifacts = [item for item in artifacts if item.get("path") != summary.path]
        artifacts.append(artifact)
        self._write_json(artifacts_path, sorted(artifacts, key=lambda item: item["path"]))

    def _read_artifacts(self, session_id: str) -> list[ArtifactSummary]:
        artifacts = self._read_json(self.session_dir(session_id) / "artifacts.json", [])
        if not isinstance(artifacts, list):
            return []
        return [
            ArtifactSummary(**artifact)
            for artifact in artifacts
            if isinstance(artifact, dict)
        ]

    def _session_summary(self, session_id: str) -> SessionSummary:
        session_dir = self.ensure(session_id)
        messages = self._read_json(session_dir / "messages.json", [])
        artifacts = self._read_artifacts(session_id)
        events, _ = EventStore(self.events_path(session_id)).read_from(0)
        latest_message = None
        if isinstance(messages, list):
            latest_message = next(
                (
                    message.get("content")
                    for message in reversed(messages)
                    if isinstance(message, dict) and message.get("content")
                ),
                None,
            )

        status = "idle"
        for stored_event in events:
            if stored_event.event.type == "status" and stored_event.event.value:
                status = stored_event.event.value

        return SessionSummary(
            session_id=session_id,
            created_at=self._format_timestamp(session_dir.stat().st_ctime),
            updated_at=self._format_timestamp(self._session_updated_at(session_id)),
            message_count=len(messages) if isinstance(messages, list) else 0,
            artifact_count=len(artifacts),
            latest_message=latest_message,
            status=status,
        )

    def _format_timestamp(self, value: float) -> str:
        return datetime.fromtimestamp(value, timezone.utc).isoformat()

    def _session_updated_at(self, session_id: str) -> float:
        session_dir = self.session_dir(session_id)
        candidates = [
            session_dir,
            session_dir / "messages.json",
            session_dir / "artifacts.json",
            session_dir / "events.jsonl",
        ]
        workspace = self.workspace_dir(session_id)
        if workspace.exists():
            candidates.extend(path for path in workspace.rglob("*") if path.is_file())
        return max(path.stat().st_mtime for path in candidates if path.exists())


def seed_session_events(session_manager: SessionManager, session_id: str) -> None:
    EventStore(session_manager.events_path(session_id)).append(
        AgentEvent(type="status", value="idle"),
    )
