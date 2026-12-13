from app.modules.knowledge.loader import load_document
from app.modules.knowledge.splitter import split_documents


def prepare_knowledge_base(source):
    documents = load_document(
        source["file_path"],
        organization=source["organization"],
        source_title=source["source_title"],
        source_url=source["source_url"],
    )
    return split_documents(documents)


def index_knowledge_base(sources):
    """Load and split the local scientific knowledge sources.

    Retrieval is performed locally with BM25, so deployment does not
    depend on a paid embedding-inference endpoint or persistent disk.
    """
    chunks = []

    for source in sources:
        chunks.extend(prepare_knowledge_base(source))

    if not chunks:
        raise ValueError("The astronomy knowledge base contains no documents.")

    return chunks
