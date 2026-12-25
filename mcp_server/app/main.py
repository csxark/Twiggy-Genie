"""ASGI entry point. Works from repo root and in isolated Vercel builds."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[2]
BACKEND_PATH = REPO_ROOT / "backend"
BUNDLED_PATH = HERE.parents[1] / "_bundled"

for candidate in (REPO_ROOT, BACKEND_PATH, BUNDLED_PATH):
    if candidate.exists() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

# When loaded as `app.main:app` with cwd=mcp_server/, Python caches
# mcp_server/app as sys.modules["app"], shadowing backend's `app` package.
loaded_app = sys.modules.get("app")
if loaded_app is not None and getattr(loaded_app, "__file__", None):
    if Path(loaded_app.__file__).resolve().parent == HERE.parent:
        del sys.modules["app"]

from mcp_server.app.server import app  # noqa: E402

__all__ = ["app"]
