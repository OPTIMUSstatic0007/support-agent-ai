from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or `.env`."""

    app_name: str = "Support Agent AI"
    app_version: str = "0.2.0"
    debug: bool = False

    data_dir: Path = ROOT / "data"
    packs_dir: Path = ROOT / "packs"
    private_packs_dir: Path = ROOT / "packs-private"
    default_pack: str = "dental-clinic"

    # "ollama" runs on this computer and needs no key. "gemini" needs google_api_key.
    llm_provider: str = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "gemma4:12b"
    ollama_embed_model: str = "bge-m3"
    google_api_key: str = ""
    gemini_model: str = ""
    gemini_embed_model: str = "gemini-embedding-001"
    llm_timeout_seconds: float = 90

    # The owner page stays closed until a password is set.
    owner_password: str = ""

    max_message_chars: int = 1000
    messages_per_minute: int = 12
    daily_message_limit: int = 1000
    # Search results below this similarity count as "not covered".
    min_similarity: float = 0.45

    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
