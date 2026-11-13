from types import SimpleNamespace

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


def make_chunk(content):
    return SimpleNamespace(
        page_content=content,
        metadata={"source_url": "NASA"}
    )


store = FakeVectorStore()

# First synchronization
result = sync_vector_store(
    store,
    [make_chunk("Dark matter affects gravity.")]
)

print("First sync:", result)

# Repeat identical content
result = sync_vector_store(
    store,
    [make_chunk("Dark matter affects gravity.")]
)

print("Second sync:", result)

# Change the source content
result = sync_vector_store(
    store,
    [make_chunk("Dark matter affects galaxy rotation.")]
)

print("Updated sync:", result)

print("Final records:", len(store._collection.records))

# Verify that synchronizing NASA does not delete ESA records
store._collection.records["esa-test-record"] = {
    "source_url": "ESA"
}

result = sync_vector_store(
    store,
    [make_chunk("Dark matter affects galaxy rotation.")]
)

print("NASA sync:", result)
print("ESA record preserved:",
      "esa-test-record" in store._collection.records)