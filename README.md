# ASTRA

**An astronomy discovery and scientific investigation platform.**

ASTRA combines real astronomy discoveries, curated scientific material, and an AI-assisted investigation interface. It is a modular FastAPI application with a static HTML, CSS, and JavaScript frontend.

[Live application](https://astra-cosmic-discovery.vercel.app/) · [Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md)

## Capabilities

- **Discover:** retrieve and normalize astronomy content from NASA and ESA/Hubble.
- **Investigate:** ask astronomy questions and receive answers grounded in ASTRA's curated knowledge files.
- **Explore events:** display upcoming astronomy events from the configured calendar feed.
- **Learn:** explore space-science topics through the interactive frontend.

ASTRA is actively evolving. The default branch is the source of truth for integrated features; open pull requests and preview deployments may contain work that is not yet released.

## Architecture

The application follows a modular-monolith design. FastAPI exposes the HTTP API and serves the frontend. Discovery clients integrate with NASA and ESA/Hubble. The knowledge module loads local astronomy documents and retrieves relevant material with BM25. The investigation module coordinates retrieval and a configurable language-model provider.

See [docs/architecture.md](docs/architecture.md) for module responsibilities and current constraints.

## Repository layout

    app/
      api/routes/          HTTP route handlers
      modules/
        discovery/         NASA and ESA integrations
        knowledge/         document loading, retrieval, model chain
        mystery/           investigation orchestration
      schemas/             request and response models
      main.py              FastAPI application and static frontend mount
    data/knowledge_base/   curated astronomy reference material
    docs/                  engineering documentation
    frontend-claude/
      ASTRA_NASA_frontend/ static frontend assets
    tests/                 automated tests
    .github/workflows/     continuous integration

## Local development

Requirements: Python 3.11+, and Node.js 20+ for JavaScript syntax checks. A Groq API key is needed for hosted inference, or configure a local Ollama model.

1. Clone the repository:

       git clone https://github.com/annashahh785-commits/ASTRA---Cosmic-Discovery-Platform.git
       cd ASTRA---Cosmic-Discovery-Platform

2. Create and activate a virtual environment.

   Windows PowerShell:

       py -3.11 -m venv .venv
       .venv\Scripts\Activate.ps1

   macOS / Linux:

       python3.11 -m venv .venv
       source .venv/bin/activate

3. Install dependencies:

       python -m pip install --upgrade pip
       pip install -r requirements.txt

4. Copy .env.example to .env. For Groq, set ASTRA_LLM_PROVIDER=groq and GROQ_API_KEY. For Ollama, set ASTRA_LLM_PROVIDER=ollama and configure OLLAMA_MODEL.

5. Start the app from the repository root:

       python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000/ for the website, http://127.0.0.1:8000/health for health, and http://127.0.0.1:8000/docs for the API reference. FastAPI serves the frontend; a second static server is not required for the default workflow.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /health | Basic service health |
| GET | /discover | NASA and ESA discoveries |
| GET | /events | Upcoming astronomy events |
| POST | /chat | Evidence-grounded investigation |
| GET | /docs | Interactive OpenAPI reference |

Example request:

    curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" -d "{\"question\":\"What evidence supports dark matter?\"}"

The chat endpoint requires a configured model provider. Discovery and event endpoints depend on upstream services being available.

## Verification

    python -m pytest -q
    python -m compileall -q app tests
    node --check frontend-claude/ASTRA_NASA_frontend/api.js
    node --check frontend-claude/ASTRA_NASA_frontend/app.js
    node --check frontend-claude/ASTRA_NASA_frontend/astra-scene.js

GitHub Actions runs Python tests, Python compilation, and JavaScript syntax checks for pull requests targeting main.

## Configuration and security

Never commit .env files, API keys, database credentials, SMTP credentials, or access tokens. Use encrypted environment variables in hosted environments. Rotate any credential that has been committed or exposed.

## Deployment

The public application is hosted on Vercel: https://astra-cosmic-discovery.vercel.app/

Production settings are managed in the Vercel project. A preview deployment is not production. Do not run production database migrations without a backup and an explicit release procedure.

## License

No license has been published. Public visibility does not grant permission to reuse the source; the repository owner must choose a license.
