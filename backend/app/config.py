from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "Loci"
    auth_username: str = os.getenv("LOCI_AUTH_USERNAME", "admin")
    auth_password: str = os.getenv("LOCI_AUTH_PASSWORD", "loci-local")
    auth_secret: str = os.getenv("LOCI_AUTH_SECRET", "change-this-local-secret")
    auth_cookie_name: str = "loci_auth"
    auth_session_seconds: int = int(os.getenv("LOCI_AUTH_SESSION_SECONDS", "86400"))
    ollama_url: str = "http://localhost:11434"
    model: str = os.getenv("LOCI_MODEL", "gemma4:e4b")
    fast_model: str | None = os.getenv("LOCI_FAST_MODEL") or None
    planner_model: str | None = os.getenv("LOCI_PLANNER_MODEL") or None
    generator_model: str | None = os.getenv("LOCI_GENERATOR_MODEL") or None
    repair_model: str | None = os.getenv("LOCI_REPAIR_MODEL") or None
    planner_num_predict: int = int(os.getenv("LOCI_PLANNER_NUM_PREDICT", "512"))
    generator_num_predict: int = int(os.getenv("LOCI_GENERATOR_NUM_PREDICT", "4096"))
    repair_num_predict: int = int(os.getenv("LOCI_REPAIR_NUM_PREDICT", "2048"))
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

    @property
    def auth_users_path(self) -> Path:
        return self.backend_root / "auth_users.json"

    @property
    def planning_model(self) -> str:
        return self.planner_model or self.fast_model or self.model

    @property
    def generation_model(self) -> str:
        return self.generator_model or self.model

    @property
    def fixing_model(self) -> str:
        return self.repair_model or self.fast_model or self.model


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.sessions_root.mkdir(parents=True, exist_ok=True)
    return settings
