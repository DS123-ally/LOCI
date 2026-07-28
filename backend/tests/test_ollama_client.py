import asyncio

import httpx
import pytest

from app.config import Settings
from app.ollama_client import OllamaClient, OllamaError


def test_ollama_timeout_has_actionable_retry(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def timeout(*args: object, **kwargs: object) -> None:
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", timeout)

    with pytest.raises(OllamaError) as error:
        asyncio.run(OllamaClient(settings).chat([{"role": "user", "content": "Hi"}]))

    assert "600 seconds" in str(error.value)
    assert settings.model in str(error.value)


def test_ollama_invalid_json_is_clear(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    async def invalid_json(*args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    monkeypatch.setattr(httpx.AsyncClient, "post", invalid_json)

    with pytest.raises(OllamaError, match="invalid JSON"):
        asyncio.run(OllamaClient(settings).chat([{"role": "user", "content": "Hi"}]))


def test_ollama_request_uses_default_model_performance_settings(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    captured_payload: dict[str, object] = {}

    async def capture_request(*args: object, **kwargs: object) -> httpx.Response:
        captured_payload.update(kwargs["json"])  # type: ignore[arg-type]
        return httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "Ready"}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", capture_request)
    result = asyncio.run(
        OllamaClient(settings).chat(
            [{"role": "user", "content": "Hi"}],
            num_predict=768,
        ),
    )

    assert result.content == "Ready"
    assert captured_payload["model"] == "gemma4:e4b"
    assert captured_payload["think"] is False
    assert captured_payload["keep_alive"] == "30m"
    assert captured_payload["options"] == {
        "temperature": 0.3,
        "top_p": 0.9,
        "num_ctx": 4096,
        "num_predict": 768,
    }


def test_settings_can_route_fast_model_to_planning_and_repair(
    settings: Settings,
) -> None:
    tuned_settings = settings.model_copy(update={"fast_model": "qwen2.5-coder:1.5b"})

    assert tuned_settings.planning_model == "qwen2.5-coder:1.5b"
    assert tuned_settings.generation_model == "gemma4:e4b"
    assert tuned_settings.fixing_model == "qwen2.5-coder:1.5b"
