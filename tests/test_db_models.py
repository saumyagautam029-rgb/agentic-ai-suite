from sqlalchemy import create_engine, inspect

from app.db.models import Base


def test_sqlalchemy_schema_creates_all_expected_tables():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    tables = set(inspect(engine).get_table_names())
    expected = {
        "sessions",
        "messages",
        "agent_runs",
        "tool_calls",
        "approvals",
        "audit_logs",
    }
    assert expected.issubset(tables)
