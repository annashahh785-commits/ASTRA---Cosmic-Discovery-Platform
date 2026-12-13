from langchain_community.retrievers import BM25Retriever
from langchain_core.runnables import RunnableLambda


# Expand common astronomy terms so keyword retrieval can connect natural
# language questions with the terminology used in the reference documents.
QUERY_TERMS = {
    "black hole": "event horizon singularity accretion disk Schwarzschild Kerr",
    "black holes": "event horizon singularity accretion disk Schwarzschild Kerr",
    "spacetime": "space-time general relativity curvature gravity geodesic",
    "gravity": "gravitational field spacetime curvature general relativity mass",
    "gravitational wave": "gravitational waves LIGO spacetime ripples binary merger",
    "neutron star": "neutron stars pulsar magnetar dense stellar remnant",
    "exoplanet": "exoplanets extrasolar planets transit radial velocity habitable zone",
    "planet": "planetary system orbit atmosphere formation",
    "dark matter": "galaxy rotation gravitational lensing mass cosmology",
    "dark energy": "cosmic expansion accelerated expansion cosmological constant",
    "galaxy": "galaxies Milky Way stars gas dust dark matter",
    "star": "stellar evolution nuclear fusion supernova white dwarf",
    "big bang": "early universe cosmic microwave background expansion",
}


def expand_query(question):
    normalized = question.lower()
    additions = []

    for phrase, terms in QUERY_TERMS.items():
        if phrase in normalized:
            additions.append(terms)

    return f"{question} {' '.join(additions)}".strip()


def create_retriever(documents):
    """Create a local BM25 retriever with astronomy-aware query expansion."""
    if not documents:
        raise ValueError("Cannot create a retriever without knowledge documents.")

    retriever = BM25Retriever.from_documents(documents, k=5)
    return RunnableLambda(
        lambda question: retriever.invoke(expand_query(question))
    )
