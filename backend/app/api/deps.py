import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories.users import find_user

bearer = HTTPBearer(auto_error=False)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if credentials is None:
        raise HTTPException(401, detail={"code": "AUTH_REQUIRED", "message": "Bearer token required."}, headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, detail={"code": "INVALID_TOKEN", "message": "Bearer token is invalid or expired."}, headers={"WWW-Authenticate": "Bearer"}) from None
    user = find_user(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, detail={"code": "INVALID_TOKEN", "message": "Bearer token user no longer exists."})
    return user
