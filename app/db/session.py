from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.database import _resolve_sqlite_path
from app.db.models import Base


def _sqlite_sqlalchemy_url() -> str:
    settings = get_settings()
    db_path = _resolve_sqlite_path(settings.database_url)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path.as_posix()}"


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    url = _sqlite_sqlalchemy_url()
    return create_engine(
        url,
        connect_args={"check_same_thread": False},
        future=True,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False)


def init_orm_db() -> None:
    """Create SQLAlchemy ORM tables on the same SQLite database file."""
    Base.metadata.create_all(bind=get_engine())
