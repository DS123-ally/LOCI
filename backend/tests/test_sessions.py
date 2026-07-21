import json

import pytest
from fastapi import HTTPException

from app.sessions import SessionManager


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
