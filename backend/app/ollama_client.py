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


RESOURCE_ERROR_HINTS = (
    "cuda",
    "memory",
    "out of memory",
    "runner process",
    "system memory",
    "vram",
)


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
        num_predict: int = 4096,
    ) -> OllamaChatResult:
        selected_model = model or self.settings.model
        payload = {
            "model": selected_model,
            "stream": False,
            "think": self.settings.ollama_think,
            "keep_alive": self.settings.ollama_keep_alive,
            "messages": messages,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
                "num_ctx": self.settings.ollama_num_ctx,
                "num_predict": num_predict,
            },
        }

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.ollama_timeout_seconds, connect=10),
            ) as client:
                response = await client.post(
                    f"{self.settings.ollama_url}/api/chat",
                    json=payload,
                )
        except httpx.ConnectError as exc:
            raise OllamaUnavailable(
                "Ollama is not running on localhost:11434",
            ) from exc
        except httpx.TimeoutException as exc:
            timeout_seconds = int(self.settings.ollama_timeout_seconds)
            raise OllamaError(
                f"Ollama did not respond within {timeout_seconds} seconds for "
                f"{selected_model}. The model may still be loading or generating. "
                "Keep Ollama running and retry the task.",
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

        if response.status_code == 404:
            raise OllamaModelMissing(f"Model is not available: {selected_model}")

        if not response.is_success:
            details = response.text.strip()
            if "not found" in details.lower() and "model" in details.lower():
                raise OllamaModelMissing(f"Model is not available: {selected_model}")
            if any(hint in details.lower() for hint in RESOURCE_ERROR_HINTS):
                raise OllamaError(
                    f"Ollama could not run {selected_model} with available resources. "
                    "Close GPU-heavy applications or reduce LOCI_OLLAMA_NUM_CTX, "
                    "then restart Ollama and retry. "
                    f"Details: {details[:500]}",
                )
            raise OllamaError(
                f"Ollama returned HTTP {response.status_code}: "
                f"{details[:500] or 'No error details were provided.'}",
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaError("Ollama returned an invalid JSON response.") from exc
        content = (data.get("message") or {}).get("content", "").strip()
        if not content:
            raise OllamaError("Ollama returned an empty response.")

        return OllamaChatResult(model=selected_model, content=content)
