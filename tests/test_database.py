"""Tests for ASTRA's SQLAlchemy database foundation."""

import pytest
from sqlalchemy import inspect, text

from app.database.base import Base
from app.database.session import build_engine, get_database_url


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not configured"):
        get_database_url()


def test_postgres_url_is_normalized_to_psycopg(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:password@localhost:5432/astra",
    )
    assert get_database_url() == (
        "postgresql+psycopg://user:password@localhost:5432/astra"
    )


def test_engine_connects_and_executes_sqlite_test_database():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()


def test_base_is_sqlalchemy_declarative_base():
    assert hasattr(Base, "metadata")


def test_all_account_models_create_tables_in_isolated_sqlite_database():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        table_names = set(inspect(engine).get_table_names())
        assert table_names == {
            "users",
            "user_profiles",
            "user_sessions",
            "auth_tokens",
            "saved_discoveries",
            "saved_events",
            "conversations",
            "messages",
            "user_preferences",
            "privacy_requests",
            "consent_records",
            "security_audit_events",
        }
    finally:
        engine.dispose()
