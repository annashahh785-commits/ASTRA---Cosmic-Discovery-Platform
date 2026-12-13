from app.modules.knowledge.loader import load_document
from app.modules.knowledge.splitter import split_documents
from app.modules.knowledge.vector_store import (
    sync_vector_store,
    get_persist_directory,
)
from langchain_chroma import Chroma
from app.modules.knowledge.embeddings import get_embedding_model


# A new collection prevents dimension mismatches with the previous
# OpenAI text-embedding-3-small vectors.
COLLECTION_NAME = "astra_scientific_knowledge_minilm_v1"


def prepare_knowledge_base(source):
    documents = load_document(
        source["file_path"],
        organization=source["organization"],
        source_title=source["source_title"],
        source_url=source["source_url"],
    )
    return split_documents(documents)


def index_knowledge_base(sources):
    embedding_model = get_embedding_model()
    vector_store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embedding_model,
        persist_directory=get_persist_directory(),
    )

    for source in sources:
        chunks = prepare_knowledge_base(source)
        sync_vector_store(vector_store, chunks)

    return vector_store
