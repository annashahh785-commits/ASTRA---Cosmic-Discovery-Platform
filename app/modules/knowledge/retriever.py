from langchain_community.retrievers import BM25Retriever
from langchain_core.runnables import RunnableLambda


QUERY_TERMS = {
    "black hole": "event horizon singularity accretion disk Schwarzschild Kerr",
    "black holes": "event horizon singularity accretion disk Schwarzschild Kerr",
    "spacetime": "space-time general relativity curvature gravity geodesic",
    "space-time": "spacetime general relativity curvature gravity geodesic",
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
    additions = [
        terms for phrase, terms in QUERY_TERMS.items()
        if phrase in normalized
    ]
    return f"{question} {' '.join(additions)}".strip()


def create_retriever(documents, live_research=None):
    """Hybrid local/live retriever with model-knowledge fallback handled by the chain."""
    if not documents:
        raise ValueError("Cannot create a retriever without knowledge documents.")

    retriever = BM25Retriever.from_documents(documents, k=5)

    def retrieve(question):
        expanded = expand_query(question)
        tokens = retriever.preprocess_func(expanded)
        scores = retriever.vectorizer.get_scores(tokens)
        ranked_indices = sorted(
            range(len(scores)), key=lambda index: scores[index], reverse=True
        )
        relevant_indices = [
            index for index in ranked_indices if scores[index] > 0.15
        ][:5]
        local_documents = [retriever.docs[index] for index in relevant_indices]

        # Search live scholarly material when the local collection has no useful
        # match, or when the user explicitly asks about recent/current research.
        live_documents = []
        if live_research is not None and (
            not local_documents or live_research.needs_live_research(question)
        ):
            live_documents = live_research.search_arxiv_astronomy(question)

        return local_documents + live_documents

    return RunnableLambda(retrieve)
