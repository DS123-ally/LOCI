import json

import pytest
from fastapi import HTTPException

from app.sessions import SessionManager
from app.events import EventStore
from app.models import AgentEvent


def test_create_session_initializes_workspace(session_manager: SessionManager) -> None:
    session_id = session_manager.create()
    session_dir = session_manager.session_dir(session_id)

    assert session_manager.workspace_dir(session_id).is_dir()
    assert json.loads((session_dir / "messages.json").read_text()) == []
    assert json.loads((session_dir / "artifacts.json").read_text()) == []
    assert (session_dir / "events.jsonl").read_text() == ""


@pytest.mark.parametrize("file_path", ["../secret.txt", "nested/../../secret.txt"])
def test_workspace_rejects_parent_traversal(
    session_manager: SessionManager,
    file_path: str,
) -> None:
    session_id = session_manager.create()

    with pytest.raises(HTTPException) as error:
        session_manager.write_workspace_file(session_id, file_path, "secret")

    assert error.value.status_code == 400


def test_write_file_updates_artifacts(session_manager: SessionManager) -> None:
    session_id = session_manager.create()

    session_manager.write_workspace_file(session_id, "index.html", "<h1>Loci</h1>")

    artifacts_path = session_manager.session_dir(session_id) / "artifacts.json"
    artifacts = json.loads(artifacts_path.read_text())
    assert artifacts == [{"path": "index.html", "size": 13}]


def test_session_detail_restores_messages_artifacts_and_events(
    session_manager: SessionManager,
) -> None:
    session_id = session_manager.create()
    session_manager.add_message(session_id, "user", "Build a counter")
    session_manager.write_workspace_file(session_id, "index.html", "<h1>Loci</h1>")
    event_store = EventStore(session_manager.events_path(session_id))
    event_store.append(AgentEvent(type="status", value="generating", phase="generating"))
    event_store.append(
        AgentEvent(
            type="log",
            message="running generated file checks",
            phase="testing",
            passed=True,
        ),
    )

    detail = session_manager.get_session_detail(session_id)
    summaries = session_manager.list_sessions()

    assert detail.session_id == session_id
    assert detail.messages[0].content == "Build a counter"
    assert detail.artifacts[0].path == "index.html"
    assert detail.artifacts[0].content == "<h1>Loci</h1>"
    assert detail.events[-1].event.phase == "testing"
    assert detail.events[-1].event.passed is True
    assert detail.latest_event_offset > 0
    assert summaries[0].session_id == session_id
    assert summaries[0].message_count == 1
    assert summaries[0].artifact_count == 1
