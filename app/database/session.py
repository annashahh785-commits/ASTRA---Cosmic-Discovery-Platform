"""Database engine and request-scoped SQLAlchemy sessions."""
import os
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool


def get_database_url() -> str:
    """Read and normalize the database URL without logging credentials."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured. Set it before using database-backed features.")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    parsed = make_url(url)
    if parsed.get_backend_name() == "postgresql" and os.getenv("ASTRA_ENVIRONMENT", "development").lower() == "production":
        query = dict(parsed.query)
        configured_mode = os.getenv("ASTRA_DB_SSLMODE")
        if configured_mode:
            query["sslmode"] = configured_mode
        elif query.get("sslmode") in {None, "allow", "prefer", "disable"}:
            query["sslmode"] = "require"
        url = str(parsed.set(query=query))
    return url


def build_engine(database_url: str) -> Engine:
    """Build a bounded engine; serverless instances must not retain large pools."""
    if database_url.startswith("sqlite"):
        options = {"connect_args": {"check_same_thread": False}}
        if database_url in {"sqlite://", "sqlite:///:memory:", "sqlite+pysqlite:///:memory:"}:
            options["poolclass"] = StaticPool
        return create_engine(database_url, **options)
    if os.getenv("VERCEL") or os.getenv("ASTRA_SERVERLESS", "").lower() == "true":
        return create_engine(database_url, poolclass=NullPool, pool_pre_ping=True, connect_args={"connect_timeout": 8})
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=int(os.getenv("ASTRA_DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("ASTRA_DB_MAX_OVERFLOW", "5")),
        pool_timeout=30,
        pool_recycle=1800,
        connect_args={"connect_timeout": 8},
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return build_engine(get_database_url())


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), class_=Session, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def get_optional_storage_db() -> Generator[Session | None, None, None]:
    """Optional session for public ingestion routes; never hides failures for account APIs."""
    if not os.getenv("DATABASE_URL"):
        yield None
        return
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
