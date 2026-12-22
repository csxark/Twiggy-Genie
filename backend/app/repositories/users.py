from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserProfile


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def find_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def find_profile(db: Session, user_id: int) -> UserProfile | None:
    return db.get(UserProfile, user_id)
