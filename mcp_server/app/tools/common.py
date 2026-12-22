import logging
from collections.abc import Callable
from typing import TypeVar

from mcp.server.mcpserver import Context
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.services.commerce import CommerceError
from mcp_server.app.auth import ToolFailure, authenticated_session
from mcp_server.app.schemas.common import ToolError

logger = logging.getLogger(__name__)
OutputT = TypeVar("OutputT", bound=BaseModel)

CODE_MAP = {
    "AUTH_REQUIRED": "AUTHENTICATION_REQUIRED",
    "DIETARY_RESTRICTION": "DIETARY_RESTRICTION_VIOLATION",
    "ALLERGEN_CONFLICT": "ALLERGEN_VIOLATION",
    "MIXED_RESTAURANTS": "CART_RESTAURANT_MISMATCH",
    "EMPTY_CART": "CART_EMPTY",
    "ORDER_NOT_FOUND": "ORDER_NOT_FOUND",
    "ORDER_NOT_CANCELLABLE": "ORDER_CANNOT_BE_CANCELLED",
}


def failure(output_type: type[OutputT], code: str, message: str, details: dict[str, object] | None = None) -> OutputT:
    return output_type(ok=False, error=ToolError(code=CODE_MAP.get(code, code), message=message, details=details or {}))


def execute_tool(ctx: Context, output_type: type[OutputT], operation: Callable[[Session, object], dict]) -> OutputT:
    try:
        with authenticated_session(ctx) as (db, user):
            try:
                result = operation(db, user)
                db.commit()
                return output_type(**result)
            except (ToolFailure, CommerceError) as exc:
                db.rollback()
                return failure(output_type, exc.code, exc.message, getattr(exc, "details", {}))
            except Exception as exc:
                db.rollback()
                logger.error("MCP tool operation failed (%s)", type(exc).__name__)
                return failure(output_type, "INTERNAL_ERROR", "The request could not be completed. Try again or contact support.")
    except ToolFailure as exc:
        return failure(output_type, exc.code, exc.message, exc.details)
    except Exception as exc:
        logger.error("MCP authentication or session setup failed (%s)", type(exc).__name__)
        return failure(output_type, "INTERNAL_ERROR", "The request could not be completed. Try again or contact support.")
