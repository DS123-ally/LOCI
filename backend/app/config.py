from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "Loci"
    ollama_url: str = "http://localhost:11434"
    model: str = "gemma4:e4b"
    ollama_timeout_seconds: float = float(
        os.getenv("LOCI_OLLAMA_TIMEOUT_SECONDS", "600"),
    )
    ollama_keep_alive: str = os.getenv("LOCI_OLLAMA_KEEP_ALIVE", "30m")
    ollama_num_ctx: int = int(os.getenv("LOCI_OLLAMA_NUM_CTX", "4096"))
    ollama_think: bool = os.getenv("LOCI_OLLAMA_THINK", "false").lower() == "true"
    backend_root: Path = Path(__file__).resolve().parents[1]
    session_prefix: str = "loc"
    max_file_size_bytes: int = 1_000_000
    max_workspace_size_bytes: int = 25_000_000
    command_timeout_seconds: int = 60
    max_command_output_chars: int = 20_000
    allowed_commands: tuple[str, ...] = (
        "python",
        "py",
        "node",
        "npm",
        "npx",
        "pip",
        "pytest",
        "uvicorn",
    )

    @property
    def sessions_root(self) -> Path:
        return self.backend_root / "sessions"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.sessions_root.mkdir(parents=True, exist_ok=True)
    return settings
