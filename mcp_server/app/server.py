import os

from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import text

from app.db.session import engine
from mcp_server.app.core.config import settings
from mcp_server.app.tools import register_tools

def create_server() -> MCPServer:
    instance = MCPServer(name="Twiggy Genie Commerce", version="0.1.0")
    register_tools(instance)

    @instance.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "twiggy-mcp", "transport": "streamable-http"})

    @instance.custom_route("/ready", methods=["GET"])
    async def ready(request: Request) -> JSONResponse:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse({"status": "not-ready", "code": "DATABASE_UNAVAILABLE"}, status_code=503)
        return JSONResponse({"status": "ready", "database": "available"})

    return instance


def create_app(instance: MCPServer | None = None):
    mcp_server = instance or create_server()
    return mcp_server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=settings.mcp_stateless_http or bool(os.environ.get("VERCEL")),
        session_idle_timeout=settings.mcp_session_idle_timeout,
        max_sessions=settings.mcp_max_sessions,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=not bool(os.environ.get("VERCEL")),
            allowed_hosts=settings.allowed_hosts,
        ),
    )


server = create_server()
app = create_app(server)
