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


def test_mistral_request_uses_api_key_and_chat_completions_payload(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    mistral_settings = settings.model_copy(
        update={
            "llm_provider": "mistral",
            "model": "mistral-large-latest",
            "mistral_api_key": "test-key",
        },
    )
    captured_url = ""
    captured_headers: dict[str, str] = {}
    captured_payload: dict[str, object] = {}

    async def capture_request(*args: object, **kwargs: object) -> httpx.Response:
        nonlocal captured_url
        captured_url = str(args[1])
        captured_headers.update(kwargs["headers"])  # type: ignore[arg-type]
        captured_payload.update(kwargs["json"])  # type: ignore[arg-type]
        return httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "Ready"}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", capture_request)
    result = asyncio.run(
        OllamaClient(mistral_settings).chat(
            [{"role": "user", "content": "Hi"}],
            num_predict=768,
        ),
    )

    assert result.content == "Ready"
    assert captured_url == "https://api.mistral.ai/v1/chat/completions"
    assert captured_headers["Authorization"] == "Bearer test-key"
    assert captured_payload == {
        "model": "mistral-large-latest",
        "messages": [{"role": "user", "content": "Hi"}],
        "temperature": 0.3,
        "top_p": 0.9,
        "max_tokens": 768,
    }


def test_settings_can_route_fast_model_to_planning_and_repair(
    settings: Settings,
) -> None:
    tuned_settings = settings.model_copy(update={"fast_model": "qwen2.5-coder:1.5b"})

    assert tuned_settings.planning_model == "qwen2.5-coder:1.5b"
    assert tuned_settings.generation_model == "gemma4:e4b"
    assert tuned_settings.fixing_model == "qwen2.5-coder:1.5b"


def test_settings_can_route_chat_and_coding_models(
    settings: Settings,
) -> None:
    routed_settings = settings.model_copy(
        update={
            "chat_model": "mistral-large-latest",
            "code_model": "codestral-latest",
        },
    )

    assert routed_settings.conversation_model == "mistral-large-latest"
    assert routed_settings.planning_model == "codestral-latest"
    assert routed_settings.generation_model == "codestral-latest"
    assert routed_settings.fixing_model == "codestral-latest"


def test_phase_models_override_default_code_model(
    settings: Settings,
) -> None:
    routed_settings = settings.model_copy(
        update={
            "code_model": "codestral-latest",
            "planner_model": "mistral-small-latest",
            "generator_model": "mistral-large-latest",
            "repair_model": "codestral-repair",
        },
    )

    assert routed_settings.planning_model == "mistral-small-latest"
    assert routed_settings.generation_model == "mistral-large-latest"
    assert routed_settings.fixing_model == "codestral-repair"
