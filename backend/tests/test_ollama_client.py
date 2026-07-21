import asyncio

import httpx
import pytest

from app.config import Settings
from app.ollama_client import OllamaClient, OllamaError


def test_ollama_timeout_has_actionable_fallback(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def timeout(*args: object, **kwargs: object) -> None:
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", timeout)

    with pytest.raises(OllamaError) as error:
        asyncio.run(OllamaClient(settings).chat([{"role": "user", "content": "Hi"}]))

    assert "120 seconds" in str(error.value)
    assert settings.fallback_model in str(error.value)


def test_ollama_invalid_json_is_clear(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def invalid_json(*args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    monkeypatch.setattr(httpx.AsyncClient, "post", invalid_json)

    with pytest.raises(OllamaError, match="invalid JSON"):
        asyncio.run(OllamaClient(settings).chat([{"role": "user", "content": "Hi"}]))
