from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base


def resolve_sqlite_path(database_url: str) -> Path:
    """Extract a local file path from a sqlite:/// URL."""
    prefix = "sqlite:///"
    raw_path = database_url.removeprefix(prefix) if database_url.startswith(prefix) else database_url
    path = Path(raw_path)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _sqlite_sqlalchemy_url() -> str:
    settings = get_settings()
    db_path = resolve_sqlite_path(settings.database_url)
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
