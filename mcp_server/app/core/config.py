import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    mcp_public_url: str = "http://127.0.0.1:8001/mcp"
    mcp_allowed_hosts: str = "localhost:*,127.0.0.1:*,testserver"
    mcp_max_sessions: int = 10000
    mcp_session_idle_timeout: float = 1800
    mcp_stateless_http: bool = False

    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[3] / ".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def allowed_hosts(self) -> list[str]:
        hosts = [host.strip() for host in self.mcp_allowed_hosts.split(",") if host.strip()]
        if os.environ.get("VERCEL"):
            hosts.extend(["*.vercel.app", "*.vercel.app:*", "*.internal", "*.internal:*"])
            for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
                value = (os.environ.get(env_key) or "").strip()
                if value:
                    hosts.append(value)
                    hosts.append(f"{value}:*")
        return list(dict.fromkeys(hosts))


settings = MCPSettings()
