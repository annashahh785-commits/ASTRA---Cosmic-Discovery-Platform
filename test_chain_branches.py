from unittest.mock import Mock, patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.modules.knowledge.retriever import create_retriever
from app.modules.knowledge.chain import create_investigation_chain


sample_document = Document(
    page_content="Dark matter is inferred through gravitational effects.",
    metadata={
        "organization": "NASA",
        "source_title": "What is Dark Matter?",
        "source_url": "https://science.nasa.gov/dark-matter/"
    }
)

mock_vector_store = Mock()

mock_llm = RunnableLambda(
    lambda prompt: "Mock scientific answer."
)

with patch(
    "app.modules.knowledge.chain.ChatOpenAI",
    return_value=mock_llm
):
    retriever = create_retriever(mock_vector_store)
    chain = create_investigation_chain(retriever)

    # Test 1: No documents retrieved
    mock_vector_store.similarity_search_with_relevance_scores.return_value = []

    result = chain.invoke("What is dark matter?")

    print("\nTEST 1: NO DOCUMENTS")
    print("Answer:", result["answer"])
    print("Sources:", result["sources"])

    # Test 2: Only irrelevant documents retrieved
    mock_vector_store.similarity_search_with_relevance_scores.return_value = [
        (sample_document, 0.21)
    ]

    result = chain.invoke("What is dark matter?")

    print("\nTEST 2: LOW RELEVANCE")
    print("Answer:", result["answer"])
    print("Sources:", result["sources"])

    # Test 3: Relevant document retrieved
    mock_vector_store.similarity_search_with_relevance_scores.return_value = [
        (sample_document, 0.89)
    ]

    result = chain.invoke("What is dark matter?")

    print("\nTEST 3: RELEVANT EVIDENCE")
    print("Answer:", result["answer"])
    print("Sources:", result["sources"])
    print("Evidence count:", len(result["evidence"]))