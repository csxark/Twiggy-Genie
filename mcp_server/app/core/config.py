from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    mcp_public_url: str = "http://127.0.0.1:8001/mcp"
    mcp_allowed_hosts: str = "localhost:*,127.0.0.1:*,testserver"
    mcp_max_sessions: int = 10000
    mcp_session_idle_timeout: float = 1800

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_hosts(self) -> list[str]:
        return [host.strip() for host in self.mcp_allowed_hosts.split(",") if host.strip()]


settings = MCPSettings()
