"""Persistence tests for normalized Discovery catalogue ingestion."""
from datetime import date

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
import app.models  # noqa: F401
from app.models.platform import ContentItem, ContentSource, DataSyncRun
from app.modules.discovery.persistence import persist_discoveries
from app.schemas.discovery import DiscoverySchema, DiscoverySource


def test_discovery_ingestion_is_idempotent_and_records_sync_runs():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    item = DiscoverySchema(
        title="A spiral galaxy",
        description="A scientific image.",
        image_url="https://images.example/galaxy.jpg",
        source=DiscoverySource.NASA,
        date=date(2027, 1, 1),
        source_url="https://science.nasa.gov/example-galaxy/",
        image_credit="NASA",
    )
    try:
        with SessionLocal() as db:
            persist_discoveries(db, [item])
            persist_discoveries(db, [item])
            assert db.scalar(select(func.count()).select_from(ContentSource)) == 1
            assert db.scalar(select(func.count()).select_from(ContentItem)) == 1
            runs = db.scalars(select(DataSyncRun).order_by(DataSyncRun.started_at)).all()
            assert len(runs) == 2
            assert all(run.status == "succeeded" for run in runs)
            assert sum(run.records_created for run in runs) == 1
            assert sum(run.records_updated for run in runs) == 1
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
