import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urljoin

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./twiggy.db"
    database_url_unpooled: str | None = None
    jwt_secret: str = "development-secret-change-before-deploying-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str | None = None
    jwt_audience: str | None = None
    access_token_minutes: int = 1440
    mcp_public_url: str = "http://127.0.0.1:8001/mcp"
    mcp_service_url: str | None = None
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 60
    groq_max_retries: int = 2
    groq_max_tokens: int = 4096
    groq_max_tool_iterations: int = 8
    genie_cookie_name: str = "twiggy_genie_session"
    genie_cookie_samesite: str = "lax"
    genie_cookie_secure: bool = False
    genie_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    confirmation_ttl_minutes: int = 10
    travel_speed_kmh: float = 25.0
    delivery_fee: str = "0.00"
    eval_email_domain: str = "eval.twiggy.local"

    # Both API and MCP processes load the single secret-bearing repo-root file,
    # regardless of their process working directory.
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[3] / ".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def runtime_database_url(self) -> str:
        return _psycopg_url(self.database_url)

    @property
    def migration_database_url(self) -> str:
        if self.database_url.startswith("sqlite"):
            return _psycopg_url(self.database_url)
        return _psycopg_url(self.database_url_unpooled or self.database_url)

    @property
    def resolved_mcp_url(self) -> str:
        bound = os.environ.get("MCP_SERVICE_URL") or self.mcp_service_url
        if bound:
            base = bound.strip().rstrip("/")
            if base.endswith("/mcp"):
                return base
            return urljoin(f"{base}/", "mcp")
        public = (self.mcp_public_url or "").strip().rstrip("/")
        if os.environ.get("VERCEL") and (not public or "127.0.0.1" in public or "localhost" in public):
            host = (
                os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
                or os.environ.get("VERCEL_URL")
                or ""
            ).strip().removeprefix("https://").removeprefix("http://").rstrip("/")
            if host:
                return f"https://{host}/mcp"
        return self.mcp_public_url

    @model_validator(mode="after")
    def validate_deployment_secrets(self) -> "Settings":
        if self.groq_timeout_seconds <= 0 or self.groq_max_retries < 0 or self.groq_max_tokens < 1 or self.groq_max_tokens > 65536 or self.groq_max_tool_iterations < 1:
            raise ValueError("Groq timeout, token, retry, and tool iteration settings must be positive (retries may be zero)")
        if self.app_env.casefold() == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters in production")
        if self.genie_cookie_samesite.casefold() not in {"lax", "strict", "none"}:
            raise ValueError("GENIE_COOKIE_SAMESITE must be Lax, Strict, or None")
        if self.app_env.casefold() == "production" and not (self.mcp_service_url or os.environ.get("MCP_SERVICE_URL")) and not self.mcp_public_url.casefold().startswith("https://"):
            raise ValueError("MCP_PUBLIC_URL must use HTTPS in production when MCP_SERVICE_URL binding is not set")
        return self


def _psycopg_url(value: str) -> str:
    """Use the installed psycopg 3 driver for both common PostgreSQL URL forms."""
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value.removeprefix("postgresql://")
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value.removeprefix("postgres://")
    return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
