from dataclasses import dataclass
from typing import Literal, TypedDict

import httpx

from .config import Settings


Role = Literal["system", "user", "assistant"]


class ChatMessage(TypedDict):
    role: Role
    content: str


@dataclass
class OllamaChatResult:
    model: str
    content: str


class OllamaError(RuntimeError):
    pass


class OllamaUnavailable(OllamaError):
    pass


class OllamaModelMissing(OllamaError):
    pass


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float = 0.3,
        top_p: float = 0.9,
    ) -> OllamaChatResult:
        selected_model = model or self.settings.model
        payload = {
            "model": selected_model,
            "stream": False,
            "messages": messages,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{self.settings.ollama_url}/api/chat",
                    json=payload,
                )
        except httpx.ConnectError as exc:
            raise OllamaUnavailable(
                "Ollama is not running on localhost:11434",
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

        if response.status_code == 404:
            raise OllamaModelMissing(f"Model is not available: {selected_model}")

        if not response.is_success:
            details = response.text.strip()
            if "not found" in details.lower() and "model" in details.lower():
                raise OllamaModelMissing(f"Model is not available: {selected_model}")
            raise OllamaError(details or f"Ollama returned HTTP {response.status_code}")

        data = response.json()
        content = (data.get("message") or {}).get("content", "").strip()
        if not content:
            raise OllamaError("Ollama returned an empty response.")

        return OllamaChatResult(model=selected_model, content=content)
