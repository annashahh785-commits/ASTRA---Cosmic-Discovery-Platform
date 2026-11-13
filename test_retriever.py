from unittest.mock import Mock

from langchain_core.documents import Document

from app.modules.knowledge.retriever import (
    retrieve_relevant_documents
)


documents = [
    Document(page_content="Dark matter affects gravitational motion."),
    Document(page_content="Galaxy clusters reveal dark matter."),
    Document(page_content="The Earth orbits the Sun.")
]

mock_vector_store = Mock()

mock_vector_store.similarity_search_with_relevance_scores.return_value = [
    (documents[0], 0.89),
    (documents[1], 0.76),
    (documents[2], 0.21)
]

results = retrieve_relevant_documents(
    mock_vector_store,
    "What is dark matter?"
)

print("Accepted documents:", len(results))

for document in results:
    print("Evidence:", document.page_content)