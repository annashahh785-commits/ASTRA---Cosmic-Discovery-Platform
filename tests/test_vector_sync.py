from types import SimpleNamespace

import pytest

from app.modules.knowledge.vector_store import sync_vector_store


class FakeCollection:
    def __init__(self):
        self.records = {}

    def get(self, where, include):
        source_url = where["source_url"]
        ids = [
            chunk_id
            for chunk_id, metadata in self.records.items()
            if metadata["source_url"] == source_url
        ]
        return {"ids": ids}


class FakeVectorStore:
    def __init__(self):
        self._collection = FakeCollection()

    def add_documents(self, documents, ids):
        for document, chunk_id in zip(documents, ids):
            self._collection.records[chunk_id] = document.metadata

    def delete(self, ids):
        for chunk_id in ids:
            self._collection.records.pop(chunk_id, None)


def make_chunk(content, source="NASA"):
    return SimpleNamespace(page_content=content, metadata={"source_url": source})


def test_sync_is_idempotent_for_unchanged_source():
    store = FakeVectorStore()
    chunks = [make_chunk("Dark matter affects gravity.")]

    first = sync_vector_store(store, chunks)
    second = sync_vector_store(store, chunks)

    assert first == {"added": 1, "deleted": 0, "unchanged": 0}
    assert second == {"added": 0, "deleted": 0, "unchanged": 1}
    assert len(store._collection.records) == 1


def test_sync_replaces_changed_chunks_without_deleting_other_sources():
    store = FakeVectorStore()
    store._collection.records["esa-record"] = {"source_url": "ESA"}

    sync_vector_store(store, [make_chunk("Dark matter affects gravity.")])
    result = sync_vector_store(
        store, [make_chunk("Dark matter affects galaxy rotation.")]
    )

    assert result == {"added": 1, "deleted": 1, "unchanged": 0}
    assert "esa-record" in store._collection.records
    assert len(store._collection.records) == 2


def test_sync_rejects_empty_chunk_list():
    with pytest.raises(ValueError, match="empty source"):
        sync_vector_store(FakeVectorStore(), [])


def test_sync_rejects_chunks_from_multiple_sources():
    chunks = [
        make_chunk("NASA passage", source="NASA"),
        make_chunk("ESA passage", source="ESA"),
    ]

    with pytest.raises(ValueError, match="same source"):
        sync_vector_store(FakeVectorStore(), chunks)
