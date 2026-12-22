
"""Isolated MCP interface that shares the backend's `app` package."""
import sys
from pathlib import Path

_backend_path = str(Path(__file__).resolve().parents[1] / "backend")
if _backend_path not in sys.path:
    sys.path.insert(0, _backend_path)
