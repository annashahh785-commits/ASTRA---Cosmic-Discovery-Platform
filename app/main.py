import logging
import os
from pathlib import Path

from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.deployment import assert_backend_host_supported
from app.api.routes.chat import router as chat_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.events import router as events_router
from app.api.routes.auth import router as auth_router
from app.api.routes.account_data import router as account_data_router
from app.auth.dependencies import allowed_origins, get_current_user
from app.security import RequestSizeLimitMiddleware, SecurityHeadersMiddleware
from app.database.session import get_optional_storage_db

logger = logging.getLogger(__name__)


# This backend is intentionally unsupported on Vercel/serverless runtimes.
# Run the API on an approved external ASGI service instead.
assert_backend_host_supported()

app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

@app.exception_handler(RequestValidationError)
async def safe_validation_error_handler(request, exc):
    """Never echo submitted field values (especially passwords) in 422 responses."""
    safe_errors = [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", "Invalid request value."),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})



# Allow local development and explicitly configured production frontend origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(allowed_origins()),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.include_router(discovery_router)
app.include_router(events_router)
app.include_router(chat_router)
app.include_router(auth_router)
app.include_router(account_data_router)


app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)


@app.get("/health")
def health():
    return {"status": "ok", "service": "ASTRA"}


FRONTEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "frontend-claude"
    / "ASTRA_NASA_frontend"
)

def _protected_frontend_page(request: Request, filename: str, destination: str, db: Session | None):
    """Serve website entry pages only to a verified account session."""
    if db is None:
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'><title>ASTRA unavailable</title></head>"
            "<body><main><h1>ASTRA account service unavailable</h1>"
            "<p>Account storage is not configured or is temporarily unavailable. Please try again later.</p>"
            "<a href='/account.html'>Open account access</a></main></body></html>",
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    try:
        get_current_user(request, db)
    except HTTPException as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                url=f"/account.html?next={destination}",
                status_code=303,
                headers={"Cache-Control": "no-store"},
            )
        raise
    except SQLAlchemyError as exc:
        logger.error("ASTRA website session lookup failed; error_type=%s", type(exc).__name__)
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'><title>ASTRA unavailable</title></head>"
            "<body><main><h1>ASTRA account service temporarily unavailable</h1>"
            "<p>ASTRA could not verify your account session. Please try again later.</p>"
            "<a href='/account.html'>Open account access</a></main></body></html>",
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    return FileResponse(FRONTEND_DIR / filename, headers={"Cache-Control": "no-store"})


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def protected_home(request: Request, db: Session | None = Depends(get_optional_storage_db)):
    return _protected_frontend_page(request, "index.html", "index.html", db)


@app.get("/game.html", include_in_schema=False)
def protected_cosmic_rush(request: Request, db: Session | None = Depends(get_optional_storage_db)):
    return _protected_frontend_page(request, "game.html", "game.html", db)


# Mount the website after API routes so API endpoints keep priority over the
# frontend catch-all route.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
