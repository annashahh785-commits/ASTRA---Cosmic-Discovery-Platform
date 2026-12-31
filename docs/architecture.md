# Architecture

## Architectural style

ASTRA is a **modular monolith**. One FastAPI application owns the HTTP interface, application orchestration, and static frontend delivery. Domain responsibilities are separated into Python modules rather than deployed as independent services.

## Runtime components

- **FastAPI application:** app/main.py registers API routers, exposes health and events endpoints, and mounts the static frontend.
- **API layer:** app/api/routes/ contains discovery and chat handlers. Pydantic request and response models live under app/schemas/.
- **Discovery:** app/modules/discovery/ contains NASA and ESA/Hubble clients and normalization. Providers are retrieved independently so one upstream failure does not automatically discard the other's results.
- **Knowledge:** app/modules/knowledge/ contains document loading, splitting, retrieval, and language-model chain components.
- **Investigation:** app/modules/mystery/ coordinates retrieval and answer generation.
- **Frontend:** frontend-claude/ASTRA_NASA_frontend/ contains index.html, styles.css, api.js, app.js, and astra-scene.js.

## Retrieval and investigation

The current request path uses a local BM25 retriever over curated text files in data/knowledge_base/astronomy/. Query expansion maps common astronomy terms to related vocabulary. Low-scoring results are rejected so unrelated passages are not presented as evidence.

The knowledge module also contains a Chroma vector-store utility. Its presence should not be interpreted as proof that the production request path currently uses a hosted vector database.

The investigation flow is:

1. The browser sends a question to POST /chat.
2. The investigation service loads the configured scientific knowledge documents and constructs a retriever.
3. BM25 ranks documents against an expanded query.
4. If no sufficiently relevant document is found, the chain returns an insufficient-evidence response.
5. Otherwise, retrieved passages and source metadata are passed to the configured language model.
6. The API returns the answer, sources, and evidence.

## Discovery and events

The /discover endpoint retrieves NASA and ESA/Hubble data, normalizes provider records, sorts by publication date, and returns the requested number of items.

The /events endpoint reads an external iCalendar feed, normalizes upcoming entries, and caches successful results in process memory. This cache is per runtime instance, not a shared distributed cache.

## External dependencies

- NASA Science content endpoint
- ESA/Hubble image feed
- Astrovents calendar feed
- Groq-compatible inference API or local Ollama
- Python packages listed in requirements.txt

External services can fail or change response formats. Treat upstream availability as an operational dependency, not a guarantee.

## Testing

The tests/ directory contains automated tests for discovery, retrieval, investigation orchestration, and vector-store synchronization. CI performs Python dependency installation, Python compilation, automated tests, and JavaScript syntax checks.

These checks do not replace live-provider testing, production database verification, real email delivery, or a full browser journey.

## Current constraints

- The curated astronomy corpus is limited and does not cover all space-science topics.
- BM25 is lexical retrieval, not semantic embedding search.
- Scientific claims should be checked against original sources.
- The events cache is process-local and may be cold or inconsistent across serverless instances.
- The application has no dedicated metrics, tracing, or centralized structured-log pipeline.
- Account, database, and email capabilities must not be described as released until integrated, configured, and verified end to end.

## Engineering priorities

1. Establish reproducible automated tests and clear CI gates.
2. Add retrieval evaluation data and measure relevance before changing retrieval strategy.
3. Improve structured logging, error classification, and upstream timeouts.
4. Define durable storage and migration procedures before adding persistent user data.
5. Add browser-level tests for critical user journeys.
6. Document deployment, rollback, and operational ownership.
