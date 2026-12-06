"""Application configuration for SENTINEL OS."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sentinel_app_name: str = "SENTINEL OS"
    sentinel_admin_token: str = "sentinel-admin-dev-token-change-me"
    sentinel_db_path: str = str(BASE_DIR / "sentinel_os.db")
    sentinel_workspace_dir: str = str(BASE_DIR / "sentinel_workspace")
    sentinel_approval_ttl_seconds: int = 300
    sentinel_cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
