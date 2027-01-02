"""Checksum-aware persistence and loading for ASTRA's curated RAG corpus."""
import hashlib
import logging
from datetime import datetime, timezone

from langchain_core.documents import Document
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.platform import KnowledgeChunk, KnowledgeDocument
from app.modules.knowledge.pipeline import prepare_knowledge_base

logger = logging.getLogger(__name__)


def sync_knowledge_sources(db: Session, sources: list[dict]) -> int:
    """Atomically index changed source files; unchanged checksums are skipped."""
    indexed = 0
    try:
        for source in sources:
            path = source["file_path"]
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            source_key = path.name
            record = db.scalar(
                select(KnowledgeDocument).where(KnowledgeDocument.source_key == source_key)
            )
            if record is not None and record.checksum == checksum:
                continue

            chunks = prepare_knowledge_base(source)
            if record is None:
                record = KnowledgeDocument(
                    source_key=source_key,
                    organization=source["organization"],
                    source_title=source["source_title"],
                    source_url=source["source_url"],
                    checksum=checksum,
                )
                db.add(record)
                db.flush()
            else:
                db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == record.id))
                record.organization = source["organization"]
                record.source_title = source["source_title"]
                record.source_url = source["source_url"]
                record.checksum = checksum

            for index, chunk in enumerate(chunks):
                metadata = dict(chunk.metadata)
                metadata.pop("source", None)
                db.add(KnowledgeChunk(
                    document_id=record.id,
                    chunk_index=index,
                    content=chunk.page_content,
                    metadata_json=metadata,
                ))
            record.chunk_count = len(chunks)
            record.indexed_at = datetime.now(timezone.utc)
            indexed += 1

        db.commit()
        return indexed
    except Exception:
        db.rollback()
        logger.exception("Knowledge corpus indexing failed; transaction rolled back")
        raise


def load_knowledge_chunks(db: Session) -> list[Document]:
    rows = db.execute(
        select(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .order_by(KnowledgeDocument.source_key, KnowledgeChunk.chunk_index)
    ).all()
    return [
        Document(
            page_content=chunk.content,
            metadata={
                **(chunk.metadata_json or {}),
                "organization": document.organization,
                "source_title": document.source_title,
                "source_url": document.source_url,
                "source_key": document.source_key,
            },
        )
        for chunk, document in rows
    ]
