from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PathPilot AI"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = Field(
        default="postgresql+psycopg://pathpilot:pathpilot@localhost:5432/pathpilot"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins while rejecting wildcard with credentials."""
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        return [origin for origin in origins if origin != "*"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
