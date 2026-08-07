from pathlib import Path

import pytest

from app.config import Settings
from app.sessions import SessionManager


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        backend_root=tmp_path,
        command_timeout_seconds=1,
        llm_provider="ollama",
        model="gemma4:e4b",
        chat_model=None,
        code_model=None,
        mistral_api_key=None,
    )


@pytest.fixture
def session_manager(settings: Settings) -> SessionManager:
    settings.sessions_root.mkdir(parents=True)
    return SessionManager(settings)
