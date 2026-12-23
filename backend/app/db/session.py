from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_is_sqlite = settings.runtime_database_url.startswith("sqlite")
_connect_args = {"check_same_thread": False} if _is_sqlite else {}
_pool_options = {} if _is_sqlite else {"pool_size": 5, "max_overflow": 5, "pool_recycle": 300}
engine = create_engine(settings.runtime_database_url, pool_pre_ping=True, connect_args=_connect_args, **_pool_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
