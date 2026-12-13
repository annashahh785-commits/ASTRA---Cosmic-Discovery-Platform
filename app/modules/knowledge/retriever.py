from langchain_community.retrievers import BM25Retriever
from langchain_core.runnables import RunnableLambda


# Expand common astronomy terms so keyword retrieval can connect natural
# language questions with terminology used in the curated reference documents.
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
    additions = []

    for phrase, terms in QUERY_TERMS.items():
        if phrase in normalized:
            additions.append(terms)

    return f"{question} {' '.join(additions)}".strip()


def create_retriever(documents):
    """Create a local BM25 retriever and discard zero/near-zero matches."""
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

        # BM25 returns a ranking even when every document is unrelated.
        # Reject near-zero matches so unrelated topics do not become evidence.
        relevant_indices = [
            index for index in ranked_indices
            if scores[index] > 0.15
        ][:5]

        return [retriever.docs[index] for index in relevant_indices]

    return RunnableLambda(retrieve)
