"""Application configuration — all secrets from environment."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve relative sqlite files against the project root (supplynexus/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "supplynexus.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SupplyNexus"
    app_env: str = "development"
    secret_key: str = "dev-only-change-me-supplynexus-hackathon-key-32b"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Absolute path by default so seed + uvicorn always share the same DB
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    cors_origins: str = "http://localhost:8501,http://127.0.0.1:8501"
    rate_limit_login: str = "10/minute"
    gemini_api_key: str = ""
    api_base_url: str = "http://127.0.0.1:8000"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Normalize relative sqlite URLs to project root
    if settings.database_url.startswith("sqlite:///./"):
        rel = settings.database_url.replace("sqlite:///./", "", 1)
        settings.database_url = f"sqlite:///{(PROJECT_ROOT / rel).as_posix()}"
    elif settings.database_url == "sqlite:///./supplynexus.db":
        settings.database_url = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    return settings
