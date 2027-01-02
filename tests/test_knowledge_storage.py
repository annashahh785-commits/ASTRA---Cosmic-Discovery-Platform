"""Database-backed knowledge corpus persistence tests."""
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
import app.models  # noqa: F401
from app.models.platform import KnowledgeChunk, KnowledgeDocument
from app.modules.knowledge.storage import load_knowledge_chunks, sync_knowledge_sources


def test_knowledge_sync_is_checksum_aware_and_retrieves_provenance(tmp_path):
    source_file = tmp_path / "reference.txt"
    source_file.write_text("Black holes curve spacetime.\n" * 100, encoding="utf-8")
    source = {
        "file_path": source_file,
        "organization": "NASA",
        "source_title": "Black Holes",
        "source_url": "https://science.nasa.gov/universe/black-holes/",
    }
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        with session_factory() as db:
            assert sync_knowledge_sources(db, [source]) == 1
            first_count = db.scalar(select(func.count()).select_from(KnowledgeChunk))
            assert first_count > 0
            assert sync_knowledge_sources(db, [source]) == 0
            assert db.scalar(select(func.count()).select_from(KnowledgeDocument)) == 1
            assert db.scalar(select(func.count()).select_from(KnowledgeChunk)) == first_count
            retrieved = load_knowledge_chunks(db)
            assert retrieved
            assert retrieved[0].metadata["source_title"] == "Black Holes"
            assert retrieved[0].metadata["organization"] == "NASA"

            source_file.write_text("Neutron stars are compact stellar remnants.\n" * 100, encoding="utf-8")
            assert sync_knowledge_sources(db, [source]) == 1
            refreshed = load_knowledge_chunks(db)
            assert refreshed
            assert all("Neutron stars" in item.page_content for item in refreshed)
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
