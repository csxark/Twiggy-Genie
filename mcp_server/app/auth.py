"""Per-tool verification of the existing Twiggy bearer token."""
from collections.abc import Iterator
from contextlib import contextmanager

import jwt
from mcp.server.mcpserver import Context
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import User


class ToolFailure(Exception):
    def __init__(self, code: str, message: str, details: dict[str, object] | None = None):
        self.code = code
        self.message = message
        self.details = details or {}


def _bearer(headers: dict[str, str] | None) -> str:
    authorization = next((value for key, value in (headers or {}).items() if key.casefold() == "authorization"), None)
    if authorization is None:
        raise ToolFailure("AUTHENTICATION_REQUIRED", "Send Authorization: Bearer <Twiggy token> for this tool call.")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.casefold() != "bearer" or not token.strip():
        raise ToolFailure("INVALID_TOKEN", "Authorization must contain a valid Bearer token.")
    return token.strip()


@contextmanager
def authenticated_session(ctx: Context) -> Iterator[tuple[Session, User]]:
    """Verify token signature/expiry and load an active account for this call."""
    db = SessionLocal()
    try:
        token = _bearer(ctx.headers)
        try:
            from app.core.security import decode_access_token

            user_id = decode_access_token(token)
        except jwt.ExpiredSignatureError:
            raise ToolFailure("TOKEN_EXPIRED", "Twiggy bearer token has expired.") from None
        except (jwt.InvalidTokenError, ValueError, KeyError):
            raise ToolFailure("INVALID_TOKEN", "Twiggy bearer token is invalid.") from None
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            raise ToolFailure("INVALID_TOKEN", "Twiggy user is disabled or no longer exists.")
        yield db, user
    finally:
        db.close()
