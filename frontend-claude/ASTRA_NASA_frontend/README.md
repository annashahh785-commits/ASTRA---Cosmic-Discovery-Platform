# ASTRA frontend

This directory contains the static browser client served by the FastAPI application.

## Files

- index.html — page structure and navigation
- styles.css — visual system and responsive layout
- api.js — same-origin API adapter
- app.js — page interactions and data rendering
- astra-scene.js — visual scene behavior
- game.html — interactive learning experience

## Run

From the repository root:

    python -m pip install -r requirements.txt
    python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000/. FastAPI mounts this directory at the application root, so a separate static server is not required for the default local workflow.

## API contract

The frontend calls the same-origin endpoints GET /discover, GET /events, and POST /chat.

Do not hard-code production credentials or provider API keys in frontend assets.

## Verification

Run from the repository root:

    node --check frontend-claude/ASTRA_NASA_frontend/api.js
    node --check frontend-claude/ASTRA_NASA_frontend/app.js
    node --check frontend-claude/ASTRA_NASA_frontend/astra-scene.js
