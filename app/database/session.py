"""Database engine and request-scoped SQLAlchemy sessions."""

import os
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


def get_database_url() -> str:
    """Read and normalize the database URL without logging its contents."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set it in the environment "
            "before using database-backed features."
        )
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)

    # Require TLS for hosted PostgreSQL unless the operator supplied a
    # stricter explicit sslmode such as verify-full.
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    if (
        parsed.get_backend_name() == "postgresql"
        and os.getenv("ASTRA_ENVIRONMENT", "development").lower() == "production"
    ):
        query = dict(parsed.query)
        if query.get("sslmode") in {None, "allow", "prefer", "disable"}:
            query["sslmode"] = "require"
        url = str(parsed.set(query=query))
    return url


def build_engine(database_url: str) -> Engine:
    """Create an engine with safe defaults for the long-running FastAPI API."""
    if database_url.startswith("sqlite"):
        # SQLite is used only for isolated unit tests, not production hosting.
        engine_options = {"connect_args": {"check_same_thread": False}}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            engine_options["poolclass"] = StaticPool
        return create_engine(database_url, **engine_options)
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=30,
        pool_recycle=1800,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the process-wide engine, created lazily on first DB use."""
    return build_engine(get_database_url())


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the process-wide factory for request-scoped sessions."""
    return sessionmaker(
        bind=get_engine(),
        class_=Session,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that always closes its session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
