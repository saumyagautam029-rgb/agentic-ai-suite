from sqlalchemy import inspect

from app.db.database import init_db
from app.db.session import get_engine


def test_init_db_creates_both_legacy_and_orm_tables(monkeypatch, tmp_path):
    db_file = tmp_path / "suite.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    from app.core.config import get_settings
    from app.db.session import get_engine, get_session_factory

    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    resolved = init_db()
    assert resolved == db_file

    tables = set(inspect(get_engine()).get_table_names())
    assert {"agent_runs", "approval_requests"}.issubset(tables)
    assert {"sessions", "messages", "agent_runs", "tool_calls", "approvals", "audit_logs"}.issubset(tables)
