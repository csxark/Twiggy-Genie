from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./twiggy.db"
    jwt_secret: str = "development-secret-change-before-deploying-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str | None = None
    jwt_audience: str | None = None
    access_token_minutes: int = 1440
    mcp_public_url: str = "http://127.0.0.1:8001/mcp"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    genie_cookie_name: str = "twiggy_genie_session"
    genie_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    confirmation_ttl_minutes: int = 10
    travel_speed_kmh: float = 25.0
    delivery_fee: str = "0.00"
    eval_email_domain: str = "eval.twiggy.local"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_deployment_secrets(self) -> "Settings":
        if self.app_env.casefold() == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters in production")
        if self.app_env.casefold() == "production" and not self.mcp_public_url.casefold().startswith("https://"):
            raise ValueError("MCP_PUBLIC_URL must use HTTPS in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
