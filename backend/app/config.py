from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application configuration loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        # Root .env first, so backend/.env can override it for local dev.
        env_file=(BASE_DIR.parent / ".env", BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Nexus IPTV"
    app_version: str = "1.6.3"
    environment: str = "development"
    debug: bool = False

    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'iptv.db').as_posix()}"
    media_storage_dir: str = str(BASE_DIR / "data" / "media")
    max_media_upload_mb: int = 512
    media_scheduler_enabled: bool = True

    secret_key: str = "dev-secret-change-me-please-32-chars-minimum"
    # Optional independent key for encrypting client passwords. If empty, the
    # SECRET_KEY is used. Rotating it makes existing client passwords unreadable.
    password_encryption_key: str = ""
    access_token_expire_minutes: int = 720
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8080,http://127.0.0.1:8080"
    )

    # Public URL advertised to IPTV players. Leave empty to infer from the request.
    public_base_url: str = ""

    # redirect = 302 to source (saves bandwidth). proxy = streams through the API
    # (allows enforcing max_connections, but consumes server bandwidth).
    stream_mode: str = "redirect"
    stream_connect_timeout: float = 10.0
    stream_read_timeout: float = 60.0
    proxy_chunk_size: int = 65536
    upstream_user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    )
    # Many IPTV panels return 404 to browser UAs while allowing player UAs.
    media_playlist_user_agent: str = (
        "IPTV Smarters/1.0 (Linux; Android 10) ExoPlayer/2.11.4"
    )

    admin_username: str = "admin"
    admin_password: str = "admin123"
    admin_seed_enabled: bool = True

    access_log_retention_days: int = 30
    timezone: str = "America/Sao_Paulo"

    @field_validator("stream_mode")
    @classmethod
    def validate_stream_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"redirect", "proxy"}:
            raise ValueError("STREAM_MODE must be 'redirect' or 'proxy'")
        return normalized

    @field_validator("public_base_url")
    @classmethod
    def normalize_public_url(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def uses_default_secret(self) -> bool:
        return self.secret_key == "dev-secret-change-me-please-32-chars-minimum"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
