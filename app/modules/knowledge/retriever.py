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
    "kepler": "orbital mechanics elliptical orbit semi-major axis orbital period gravitational parameter",
    "orbit": "orbital mechanics Newton gravity centripetal acceleration velocity period semi-major axis",
    "orbital mechanics": "Kepler laws vis-viva equation orbital energy angular momentum eccentricity",
    "escape velocity": "gravitational potential energy conservation escape speed",
    "gravitational force": "Newton universal gravitation inverse square law gravitational constant mass",
    "rocket equation": "Tsiolkovsky rocket equation delta v exhaust velocity mass ratio",
    "redshift": "Doppler effect wavelength frequency cosmological redshift scale factor",
    "hubble": "Hubble Lemaître law recessional velocity distance Hubble constant cosmic expansion",
    "schwarzschild radius": "event horizon gravitational radius mass speed of light Newton gravitational constant",
    "relativity": "special relativity Lorentz factor spacetime general relativity Einstein field equations",
    "cosmology": "Friedmann equations Hubble parameter scale factor critical density expansion",
    "radiation": "Planck law blackbody spectrum Stefan Boltzmann Wien displacement",
    "luminosity": "stellar luminosity inverse square law flux distance",
    "parallax": "stellar parallax distance parsec trigonometric geometry",
    "telescope": "angular resolution diffraction Rayleigh criterion wavelength aperture",
}


def expand_query(question):
    normalized = question.lower()
    additions = [terms for phrase, terms in QUERY_TERMS.items() if phrase in normalized]
    return f"{question} {' '.join(additions)}".strip()


def create_retriever(documents, live_research=None):
    """Combine relevant local passages with live public-web and paper results."""
    if not documents:
        raise ValueError("Cannot create a retriever without knowledge documents.")
    retriever = BM25Retriever.from_documents(documents, k=5)

    def retrieve(question):
        expanded = expand_query(question)
        tokens = retriever.preprocess_func(expanded)
        scores = retriever.vectorizer.get_scores(tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        indices = [i for i in ranked if scores[i] > 0.15][:3]
        local_documents = [retriever.docs[i] for i in indices]

        # Always attempt a bounded live lookup so answers are not limited to the
        # small local collection. Failures are handled inside the source adapters.
        live_documents = []
        if live_research is not None:
            live_documents = live_research.search_astronomy(question, limit=6)

        combined = []
        seen = set()
        for document in local_documents + live_documents:
            url = document.metadata.get("source_url")
            key = url or (document.metadata.get("source_title"), document.page_content[:80])
            if key in seen:
                continue
            combined.append(document)
            seen.add(key)
        return combined[:8]

    return RunnableLambda(retrieve)
