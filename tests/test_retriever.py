from langchain_core.documents import Document

from app.modules.knowledge.retriever import create_retriever


def astronomy_documents():
    return [
        Document(page_content="A black hole has an event horizon and can have an accretion disk."),
        Document(page_content="Dark matter is inferred from galaxy rotation and gravitational lensing."),
        Document(page_content="Exoplanets can be detected with the transit method and radial velocity."),
        Document(page_content="Neutron stars are compact stellar remnants and some are pulsars."),
    ]


def test_retriever_returns_relevant_black_hole_document():
    results = create_retriever(astronomy_documents()).invoke(
        "How does a black hole's event horizon work?"
    )

    assert results
    assert any("event horizon" in item.page_content for item in results)


def test_retriever_rejects_unrelated_evidence():
    documents = [
        Document(page_content="Exoplanets orbit distant stars and may have atmospheres."),
        Document(page_content="Transit spectroscopy measures starlight filtered through a planet atmosphere."),
        Document(page_content="Planetary systems form from disks of gas and dust."),
        Document(page_content="A star's spectrum reveals its chemical composition."),
    ]

    results = create_retriever(documents).invoke(
        "How do black holes bend spacetime?"
    )

    assert results == []


def test_retriever_supports_dark_matter_questions():
    results = create_retriever(astronomy_documents()).invoke(
        "What evidence supports dark matter?"
    )

    assert results
    assert any("Dark matter" in item.page_content for item in results)
