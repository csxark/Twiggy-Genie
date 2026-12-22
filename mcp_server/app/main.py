"""ASGI entry point. Run from the repository root with uvicorn."""
import sys
from pathlib import Path

BACKEND_PATH = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_PATH) not in sys.path:
    sys.path.insert(0, str(BACKEND_PATH))

from mcp_server.app.server import app  # noqa: E402

__all__ = ["app"]
