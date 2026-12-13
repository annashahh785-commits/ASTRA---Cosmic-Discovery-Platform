from langchain_community.retrievers import BM25Retriever
from langchain_core.runnables import RunnableLambda


def create_retriever(documents):
    """Create a local keyword-based retriever from scientific text chunks."""
    if not documents:
        raise ValueError("Cannot create a retriever without knowledge documents.")

    retriever = BM25Retriever.from_documents(documents, k=3)
    return RunnableLambda(lambda question: retriever.invoke(question))
