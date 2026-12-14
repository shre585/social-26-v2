import os
from pathlib import Path
from typing import List, Literal

BACKEND_ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    # Load backend/.env first, then optional parent .env without overriding real env vars
    load_dotenv(BACKEND_ROOT / ".env")
    load_dotenv(BACKEND_ROOT.parent / ".env")
except ImportError:
    pass


def _get_int_env(name: str, default: int) -> int:
    try:
        val = int((os.getenv(name) or str(default)).strip())
        return val if val > 0 else default
    except (TypeError, ValueError):
        return default


def _get_path_env(name: str, default: str) -> Path:
    raw = (os.getenv(name) or default).strip() or default
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = BACKEND_ROOT / path
    return path.resolve()


def _get_cors_origins() -> List[str]:
    env_mode = (os.getenv("ENVIRONMENT") or "development").strip().lower()
    if env_mode == "production":
        default_origins = "https://social-26-v2-frontend.onrender.com,https://social-26-frontend-0c6c.onrender.com"
    else:
        default_origins = (
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:3000,http://127.0.0.1:3000"
        )

    raw = os.getenv("CORS_ORIGINS") or default_origins
    origins: List[str] = []
    for item in raw.split(","):
        cleaned = item.strip()
        if not cleaned:
            continue
        if cleaned == "*" and env_mode == "production":
            continue
        origins.append(cleaned if cleaned == "*" else cleaned.rstrip("/"))
    return origins or ["https://social-26-v2-frontend.onrender.com"]


class Settings:
    """Centralized, environment-driven application configuration."""

    ENVIRONMENT: str = (os.getenv("ENVIRONMENT") or "development").strip().lower()
    ALLOW_RUNTIME_KEY_MUTATION: bool = (
        os.getenv("ALLOW_RUNTIME_KEY_MUTATION", "false").strip().lower() in {"1", "true", "yes", "on"}
    )

    UPLOAD_DIR: Path = _get_path_env("UPLOAD_DIR", "data/uploads")
    OUTPUT_DIR: Path = _get_path_env("OUTPUT_DIR", "data/outputs")
    DATABASE_URL: str = (os.getenv("DATABASE_URL") or "").strip()

    MAX_UPLOAD_MB: int = _get_int_env("MAX_UPLOAD_MB", 1024)
    MAX_CONCURRENT_JOBS: int = _get_int_env("MAX_CONCURRENT_JOBS", 2)

    FFMPEG_BIN: str = (os.getenv("FFMPEG_BIN") or "ffmpeg").strip()
    FFPROBE_BIN: str = (os.getenv("FFPROBE_BIN") or "ffprobe").strip()
    FFMPEG_THREADS: int = _get_int_env("FFMPEG_THREADS", 2)

    WHISPER_MODEL: str = (os.getenv("WHISPER_MODEL") or "base").strip()
    WHISPER_DEVICE: str = (os.getenv("WHISPER_DEVICE") or "cpu").strip()
    WHISPER_COMPUTE: str = (os.getenv("WHISPER_COMPUTE") or "int8").strip()
    WHISPER_THREADS: int = _get_int_env("WHISPER_THREADS", 2)
    WHISPER_VAD: bool = (os.getenv("WHISPER_VAD", "true").strip().lower() in {"1", "true", "yes", "on"})

    GEMINI_API_KEY: str = (os.getenv("GEMINI_API_KEY") or "").strip()
    GEMINI_MODEL: str = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()

    OPENAI_API_KEY: str = (os.getenv("OPENAI_API_KEY") or "").strip()
    OPENAI_MODEL: str = (os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()

    ANTHROPIC_API_KEY: str = (os.getenv("ANTHROPIC_API_KEY") or "").strip()
    ANTHROPIC_MODEL: str = (os.getenv("ANTHROPIC_MODEL") or "claude-3-5-sonnet-20241022").strip()

    CORS_ORIGINS: List[str] = _get_cors_origins()

    def __init__(self) -> None:
        for attr, fallback_name in (("UPLOAD_DIR", "data/uploads"), ("OUTPUT_DIR", "data/outputs")):
            target: Path = getattr(self, attr)
            try:
                target.mkdir(parents=True, exist_ok=True)
            except OSError:
                fb = (BACKEND_ROOT / fallback_name).resolve()
                fb.mkdir(parents=True, exist_ok=True)
                setattr(self, attr, fb)

    @property
    def active_llm_provider(self) -> Literal["gemini", "openai", "anthropic", "mock"]:
        explicit = (os.getenv("LLM_PROVIDER") or "").strip().lower()
        if explicit == "gemini" and self.GEMINI_API_KEY:
            return "gemini"
        if explicit == "openai" and self.OPENAI_API_KEY:
            return "openai"
        if explicit == "anthropic" and self.ANTHROPIC_API_KEY:
            return "anthropic"
        if explicit == "mock":
            return "mock"
        if self.GEMINI_API_KEY:
            return "gemini"
        if self.OPENAI_API_KEY:
            return "openai"
        if self.ANTHROPIC_API_KEY:
            return "anthropic"
        return "mock"

    @property
    def is_ai_enabled(self) -> bool:
        return self.active_llm_provider != "mock"


settings = Settings()
