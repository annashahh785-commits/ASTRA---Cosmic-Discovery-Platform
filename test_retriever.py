from langchain_core.documents import Document

from app.modules.knowledge.retriever import create_retriever


def test_retriever_returns_relevant_black_hole_document():
    documents = [
        Document(page_content="A black hole has an event horizon and can have an accretion disk."),
        Document(page_content="Dark matter is inferred from galaxy rotation and gravitational lensing."),
        Document(page_content="Exoplanets can be detected with the transit method."),
    ]

    results = create_retriever(documents).invoke(
        "How does a black hole's event horizon work?"
    )

    assert results
    assert any("event horizon" in item.page_content for item in results)


def test_retriever_rejects_unrelated_evidence():
    documents = [
        Document(page_content="Exoplanets orbit stars beyond our Solar System."),
        Document(page_content="Transit observations measure dips in stellar brightness."),
    ]

    results = create_retriever(documents).invoke(
        "How do black holes bend spacetime?"
    )

    assert results == []


def test_retriever_supports_dark_matter_questions():
    documents = [
        Document(page_content="Dark matter is inferred through gravitational lensing and galaxy rotation."),
        Document(page_content="Neutron stars are compact remnants of massive stars."),
    ]

    results = create_retriever(documents).invoke(
        "What evidence supports dark matter?"
    )

    assert results
    assert any("Dark matter" in item.page_content for item in results)
