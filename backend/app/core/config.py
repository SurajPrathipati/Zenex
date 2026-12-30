from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Zenex 2.0 API"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = "0.2.0"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:5173"

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated list of allowed CORS origins.",
    )

    database_url: str = "postgresql+psycopg://zenex:zenex_dev_password@localhost:5432/zenex"
    redis_url: str = "redis://localhost:6379/0"

    # Auth & JWT settings (override JWT_SECRET_KEY in production!)
    jwt_secret_key: str = "dev-only-change-me-in-production-zenex-2026-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14
    email_verification_ttl_hours: int = 24
    password_reset_ttl_minutes: int = 30

    # Cookie settings
    cookie_access_name: str = "zenex_access_token"
    cookie_refresh_name: str = "zenex_refresh_token"
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_secure: bool | None = None
    cookie_domain: str | None = None

    # Email settings
    email_backend: Literal["console", "smtp"] = "console"
    email_from: str = "no-reply@zenex.local"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True

    # Object storage settings (local dev default; swap to S3-compatible in prod)
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_dir: str = "uploads"
    max_avatar_bytes: int = 2 * 1024 * 1024  # 2 MiB

    # Rate limiting
    rate_limit_enabled: bool = True

    # Peer recommendation weights (normalized internally; sum = 1.0 by default)
    rec_weight_teach_learn: float = 0.35
    rec_weight_shared_skills: float = 0.25
    rec_weight_goals: float = 0.15
    rec_weight_availability: float = 0.15
    rec_weight_branch: float = 0.10

    # LiveKit server settings (never expose LIVEKIT_API_SECRET to frontend)
    livekit_url: str = "ws://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "devsecret_change_me_in_production_min_32_chars"
    livekit_token_ttl_minutes: int = 120

    # AI Assistant settings (provider credentials stay strictly on backend)
    ai_provider: Literal["openai_compatible", "disabled"] = "openai_compatible"
    ai_api_key: str | None = None
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 30.0
    ai_daily_quota_per_user: int = 25

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env in ("staging", "production")

    def validate_production_secrets(self) -> None:
        """Fail fast when staging/production runs with default development secrets."""
        if self.app_env not in ("staging", "production"):
            return
        problems: list[str] = []
        if self.jwt_secret_key.startswith("dev-only-") or len(self.jwt_secret_key) < 32:
            problems.append("JWT_SECRET_KEY must be a unique secret of at least 32 characters.")
        if self.livekit_api_secret.startswith("devsecret_") or len(self.livekit_api_secret) < 32:
            problems.append("LIVEKIT_API_SECRET must be a unique secret of at least 32 characters.")
        if self.livekit_api_key == "devkey":
            problems.append("LIVEKIT_API_KEY must not use the default 'devkey'.")
        if not self.resolved_cookie_secure:
            problems.append("COOKIE_SECURE must be enabled in staging/production.")
        if problems:
            raise RuntimeError("Insecure production configuration: " + " ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
