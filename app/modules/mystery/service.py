import logging
from pathlib import Path

from app.modules.knowledge.pipeline import index_knowledge_base
from app.modules.knowledge.retriever import create_retriever
from app.modules.knowledge.chain import create_investigation_chain
from app.modules.knowledge.intent import (
    classify_conversation_intent,
    conversational_response,
)
from app.modules.knowledge import research

logger = logging.getLogger(__name__)


class InvestigationServiceError(Exception):
    """Raised when the investigation service cannot complete a request."""


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ASTRONOMY_DIR = PROJECT_ROOT / "data" / "knowledge_base" / "astronomy"

KNOWLEDGE_SOURCES = [
    {
        "file_path": ASTRONOMY_DIR / "dark_matter.txt",
        "organization": "NASA",
        "source_title": "What is Dark Matter?",
        "source_url": "https://science.nasa.gov/dark-matter/",
    },
    {
        "file_path": ASTRONOMY_DIR / "black_holes.txt",
        "organization": "NASA",
        "source_title": "Black Holes",
        "source_url": "https://science.nasa.gov/universe/black-holes/",
    },
    {
        "file_path": ASTRONOMY_DIR / "general_relativity.txt",
        "organization": "NASA",
        "source_title": "Black Holes and the Curvature of Spacetime",
        "source_url": "https://science.nasa.gov/universe/black-holes/",
    },
    {
        "file_path": ASTRONOMY_DIR / "neutron_stars.txt",
        "organization": "NASA",
        "source_title": "Neutron Stars",
        "source_url": "https://science.nasa.gov/universe/stars/",
    },
    {
        "file_path": ASTRONOMY_DIR / "stellar_evolution.txt",
        "organization": "NASA",
        "source_title": "Stars",
        "source_url": "https://science.nasa.gov/universe/stars/",
    },
    {
        "file_path": ASTRONOMY_DIR / "exoplanets.txt",
        "organization": "NASA",
        "source_title": "Exoplanets",
        "source_url": "https://science.nasa.gov/exoplanets/",
    },
    {
        "file_path": ASTRONOMY_DIR / "galaxies_cosmology.txt",
        "organization": "NASA",
        "source_title": "Galaxies and the Expanding Universe",
        "source_url": "https://science.nasa.gov/universe/galaxies/",
    },
    {
        "file_path": ASTRONOMY_DIR / "gravitational_waves.txt",
        "organization": "LIGO Caltech",
        "source_title": "Gravitational Waves",
        "source_url": "https://www.ligo.caltech.edu/page/what-are-gw",
    },
    {
        "file_path": ASTRONOMY_DIR / "space_mathematics.txt",
        "organization": "ASTRA Educational Reference",
        "source_title": "Space Mathematics: Equations, Models, and Derivations",
        "source_url": "",
    },
]

_investigation_chain = None


def get_investigation_chain():
    global _investigation_chain

    if _investigation_chain is None:
        documents = index_knowledge_base(KNOWLEDGE_SOURCES)
        retriever = create_retriever(documents, live_research=research)
        _investigation_chain = create_investigation_chain(retriever)

    return _investigation_chain


def investigate(question: str, conversation_history=None):
    try:
        intent = classify_conversation_intent(question)
        if intent != "astronomy":
            return {
                "answer": conversational_response(intent),
                "sources": [],
                "evidence": [],
            }

        chain = get_investigation_chain()
        return chain.invoke({\n            \"question\": question,\n            \"conversation_history\": conversation_history or [],\n        })

    except Exception as exc:
        logger.exception("ASTRA investigation failed")
        raise InvestigationServiceError(
            "The investigation could not be completed."
        ) from exc
