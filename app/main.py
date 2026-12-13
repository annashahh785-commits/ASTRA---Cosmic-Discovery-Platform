from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.discovery import router as discovery_router
from app.api.routes.chat import router as chat_router


app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

# Keep local development origins available. In production the frontend
# and API are served from the same origin, so browser CORS is not required.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5501",
        "http://localhost:5501",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(discovery_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "ASTRA"}


FRONTEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "frontend-claude"
    / "ASTRA_NASA_frontend"
)

# Mount the website after API routes so /discover, /chat, and /health
# remain API endpoints while the root serves the ASTRA frontend.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
