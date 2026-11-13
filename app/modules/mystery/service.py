from pathlib import Path

from app.modules.knowledge.pipeline import index_knowledge_base
from app.modules.knowledge.retriever import create_retriever
from app.modules.knowledge.chain import create_investigation_chain

class InvestigationServiceError(Exception):
    """Raised when the investigation service cannot complete a request."""


PROJECT_ROOT = Path(__file__).resolve().parents[3]

KNOWLEDGE_SOURCES = [
    {
        "file_path": (
            PROJECT_ROOT
            / "data"
            / "knowledge_base"
            / "astronomy"
            / "dark_matter.txt"
        ),
        "organization": "NASA",
        "source_title": "What is Dark Matter?",
        "source_url": "https://science.nasa.gov/dark-matter/"
    }
]

_investigation_chain = None


def get_investigation_chain():
    global _investigation_chain

    if _investigation_chain is None:
        vector_store = index_knowledge_base(KNOWLEDGE_SOURCES)
        retriever = create_retriever(vector_store)
        _investigation_chain = create_investigation_chain(retriever)

    return _investigation_chain


def investigate(question: str):
    try:
        chain = get_investigation_chain()
        return chain.invoke(question)

    except Exception as exc:
        raise InvestigationServiceError(
            "The investigation could not be completed."
        ) from exc