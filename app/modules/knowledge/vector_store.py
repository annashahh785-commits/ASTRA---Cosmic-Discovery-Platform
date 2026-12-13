import hashlib
import os
from pathlib import Path

from langchain_chroma import Chroma

from app.modules.knowledge.embeddings import get_embedding_model


def get_persist_directory():
    """Return writable Chroma storage for the current runtime."""
    if os.getenv("VERCEL"):
        return "/tmp/astra_vector_store"

    project_root = Path(__file__).resolve().parents[3]
    return str(project_root / "data" / "vector_store")


def generate_chunk_ids(chunks):
    chunk_ids = []

    for chunk in chunks:
        source = chunk.metadata.get("source_url", "unknown")

        chunk_identity = f"{source}:{chunk.page_content.strip()}"

        chunk_id = hashlib.sha256(
            chunk_identity.encode("utf-8")
        ).hexdigest()

        chunk_ids.append(chunk_id)

    return chunk_ids

def sync_vector_store(vector_store, chunks):
    if not chunks:
        raise ValueError("Cannot synchronize an empty source.")

    source_url = chunks[0].metadata.get("source_url")

    if not source_url:
        raise ValueError("Source URL is required for synchronization.")

    if any(
        chunk.metadata.get("source_url") != source_url
        for chunk in chunks
    ):
        raise ValueError("All chunks must belong to the same source.")

    new_ids = generate_chunk_ids(chunks)

    existing_records = vector_store._collection.get(
        where={"source_url": source_url},
        include=["metadatas"]
    )

    existing_ids = set(existing_records["ids"])
    incoming_ids = set(new_ids)

    ids_to_add = incoming_ids - existing_ids
    ids_to_delete = existing_ids - incoming_ids

    chunks_by_id = dict(zip(new_ids, chunks))

    if ids_to_add:
        vector_store.add_documents(
            documents=[chunks_by_id[chunk_id] for chunk_id in ids_to_add],
            ids=list(ids_to_add)
        )

    if ids_to_delete:
        vector_store.delete(ids=list(ids_to_delete))

    return {
        "added": len(ids_to_add),
        "deleted": len(ids_to_delete),
        "unchanged": len(incoming_ids & existing_ids)
    }

def create_vector_store(chunks):
    embedding_model = get_embedding_model()

    vector_store = Chroma(
        collection_name="astra_scientific_knowledge",
        embedding_function=embedding_model,
        persist_directory=get_persist_directory()
    )

    sync_vector_store(vector_store, chunks)

    return vector_store