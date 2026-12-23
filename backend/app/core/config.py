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
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 60
    groq_max_retries: int = 2
    groq_max_tokens: int = 4096
    groq_max_tool_iterations: int = 8
    genie_cookie_name: str = "twiggy_genie_session"
    genie_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    confirmation_ttl_minutes: int = 10
    travel_speed_kmh: float = 25.0
    delivery_fee: str = "0.00"
    eval_email_domain: str = "eval.twiggy.local"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_deployment_secrets(self) -> "Settings":
        if self.groq_timeout_seconds <= 0 or self.groq_max_retries < 0 or self.groq_max_tokens < 1 or self.groq_max_tokens > 65536 or self.groq_max_tool_iterations < 1:
            raise ValueError("Groq timeout, token, retry, and tool iteration settings must be positive (retries may be zero)")
        if self.app_env.casefold() == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters in production")
        if self.app_env.casefold() == "production" and not self.mcp_public_url.casefold().startswith("https://"):
            raise ValueError("MCP_PUBLIC_URL must use HTTPS in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
