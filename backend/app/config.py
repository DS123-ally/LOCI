from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel


def _load_dotenv() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    for env_path in (backend_root / ".env", backend_root.parent / ".env"):
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_dotenv()


class Settings(BaseModel):
    app_name: str = "Loci"
    auth_username: str = os.getenv("LOCI_AUTH_USERNAME", "admin")
    auth_password: str = os.getenv("LOCI_AUTH_PASSWORD", "loci-local")
    auth_secret: str = os.getenv("LOCI_AUTH_SECRET", "change-this-local-secret")
    auth_cookie_name: str = "loci_auth"
    auth_session_seconds: int = int(os.getenv("LOCI_AUTH_SESSION_SECONDS", "86400"))
    auth_cookie_samesite: str = os.getenv("LOCI_AUTH_COOKIE_SAMESITE", "lax").lower()
    auth_cookie_secure: bool = os.getenv("LOCI_AUTH_COOKIE_SECURE", "false").lower() == "true"
    allowed_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "LOCI_ALLOWED_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    )
    ollama_url: str = "http://localhost:11434"
    llm_provider: str = os.getenv("LOCI_LLM_PROVIDER", "ollama").lower()
    model: str = os.getenv("LOCI_MODEL", "gemma4:e4b")
    chat_model: str | None = os.getenv("LOCI_CHAT_MODEL") or None
    code_model: str | None = os.getenv("LOCI_CODE_MODEL") or None
    mistral_api_key: str | None = os.getenv("MISTRAL_API_KEY") or None
    mistral_url: str = os.getenv("LOCI_MISTRAL_URL", "https://api.mistral.ai/v1")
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
        return self.planner_model or self.fast_model or self.code_model or self.model

    @property
    def generation_model(self) -> str:
        return self.generator_model or self.code_model or self.model

    @property
    def fixing_model(self) -> str:
        return self.repair_model or self.fast_model or self.code_model or self.model

    @property
    def conversation_model(self) -> str:
        return self.chat_model or self.model

    @property
    def llm_provider_name(self) -> str:
        return "Mistral" if self.llm_provider == "mistral" else "Ollama"

    @property
    def model_missing_hint(self) -> str:
        if self.llm_provider == "mistral":
            return f"Check LOCI_MODEL and your MISTRAL_API_KEY for {self.model}"
        return f"Run: ollama pull {self.model}"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.sessions_root.mkdir(parents=True, exist_ok=True)
    return settings
