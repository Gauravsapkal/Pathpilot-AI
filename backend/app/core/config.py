import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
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

    secret_key: str = "dev-secret-key-change-in-production-min-32"
    jwt_secret_key: str = "dev-jwt-secret-key-change-in-production-min-32"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    email_verification_expire_hours: int = 24
    password_reset_expire_minutes: int = 30
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    frontend_base_url: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_origin_regex: str = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"

    database_url: str = Field(
        default="postgresql+psycopg://pathpilot:pathpilot@localhost:5432/pathpilot"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")
    rate_limit_enabled: bool = True

    email_transport: Literal["console", "smtp", "resend", "brevo", "disabled"] = "console"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    resend_api_key: str = ""
    brevo_api_key: str = ""
    email_from: str = "noreply@pathpilot.local"
    resend_from: str = ""

    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "in"
    job_sync_interval_minutes: int = 360
    job_expiry_days: int = 45

    llm_provider: Literal["gemini", "openai_compatible", "rules_demo"] = "rules_demo"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    github_client_id: str = ""
    github_client_secret: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""

    s3_endpoint_url: str = ""
    s3_bucket: str = "pathpilot-private"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "us-east-1"

    resume_max_bytes: int = 5 * 1024 * 1024
    resume_max_pages: int = 12

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Ensure PaaS postgres:// / postgresql:// URLs select the installed psycopg v3 driver."""
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins while rejecting wildcard with credentials."""
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        return [origin for origin in origins if origin != "*"]

    def is_origin_allowed(self, origin: str) -> bool:
        """Return True if origin matches explicit ALLOWED_ORIGINS or ALLOWED_ORIGIN_REGEX."""
        if origin in self.allowed_origins_list:
            return True
        if self.allowed_origin_regex:
            return bool(re.fullmatch(self.allowed_origin_regex, origin))
        return False

    def validate_production_safety(self) -> None:
        """Fail fast when production mode starts with weak or placeholder secrets."""
        if self.app_env != "production":
            return
        for field_name, value in (
            ("SECRET_KEY", self.secret_key),
            ("JWT_SECRET_KEY", self.jwt_secret_key),
        ):
            lowered = value.lower()
            if (
                len(value) < 32
                or "dev-" in lowered
                or "replace-with" in lowered
                or "change-in-production" in lowered
            ):
                raise RuntimeError(
                    f"{field_name} must be a strong random secret (>= 32 chars) in production"
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
