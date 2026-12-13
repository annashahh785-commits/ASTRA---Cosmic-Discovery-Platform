from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.modules.knowledge.retriever import create_retriever
from app.modules.knowledge.chain import (
    INSUFFICIENT_EVIDENCE,
    create_investigation_chain,
)


def sample_documents():
    return [
        Document(
            page_content=(
                "A black hole is a compact region of spacetime bounded by an "
                "event horizon. Strong gravity bends the paths of light."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Black Holes",
                "source_url": "https://science.nasa.gov/universe/black-holes/",
            },
        ),
        Document(
            page_content=(
                "Exoplanets are planets beyond our Solar System. "
                "Transit observations measure dips in stellar brightness."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Exoplanets",
                "source_url": "https://science.nasa.gov/exoplanets/",
            },
        ),
        Document(
            page_content=(
                "Neutron stars are dense remnants of massive stars. "
                "Pulsars emit beams of radiation as they rotate."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Neutron Stars",
                "source_url": "https://science.nasa.gov/universe/stars/",
            },
        ),
    ]


def test_chain_returns_insufficient_evidence_for_unrelated_question():
    mock_llm = RunnableLambda(lambda prompt: "This should not be called.")
    with patch("app.modules.knowledge.chain.get_chat_model", return_value=mock_llm):
        chain = create_investigation_chain(create_retriever(sample_documents()))
        result = chain.invoke("What powers distant quasars and their jets?")

    assert result["answer"] == INSUFFICIENT_EVIDENCE
    assert result["sources"] == []
    assert result["evidence"] == []


def test_chain_uses_relevant_evidence_and_returns_source_metadata():
    mock_llm = RunnableLambda(lambda prompt: "A black hole has an event horizon.")
    with patch("app.modules.knowledge.chain.get_chat_model", return_value=mock_llm):
        chain = create_investigation_chain(create_retriever(sample_documents()))
        result = chain.invoke("What is a black hole and what is its event horizon?")

    assert "event horizon" in result["answer"]
    assert len(result["sources"]) == 1
    assert result["sources"][0]["organization"] == "NASA"
    assert result["evidence"]
