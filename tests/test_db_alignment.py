from sqlalchemy import inspect

from app.core.config import get_settings
from app.db.database import init_db
from app.db.session import get_engine, get_session_factory, resolve_sqlite_path


def test_init_db_creates_both_legacy_and_orm_tables(monkeypatch, tmp_path):
    db_file = tmp_path / "suite.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setattr(
        get_settings(),
        "database_url",
        db_url,
        raising=False,
    )

    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    # If pydantic-settings still reads .env, bypass env_file for this test.
    settings_cls = type(get_settings())
    if getattr(settings_cls, "model_config", None):
        monkeypatch.setattr(
            "app.db.session.get_settings",
            lambda: type("Cfg", (), {"database_url": db_url})(),
        )
        monkeypatch.setattr(
            "app.db.database.get_settings",
            lambda: type("Cfg", (), {"database_url": db_url})(),
        )

    resolved = init_db()
    assert resolved == resolve_sqlite_path(db_url)
    assert resolved == db_file

    tables = set(inspect(get_engine()).get_table_names())
    assert {"agent_runs", "approval_requests"}.issubset(tables)
    assert {
        "sessions",
        "messages",
        "agent_runs",
        "tool_calls",
        "approvals",
        "audit_logs",
    }.issubset(tables)
