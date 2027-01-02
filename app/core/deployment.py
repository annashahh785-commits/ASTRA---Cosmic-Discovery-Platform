"""Runtime deployment policy for the ASTRA FastAPI backend."""

import os


def assert_backend_host_supported() -> None:
    """Fail fast when the backend is started in a Vercel/serverless runtime.

    ASTRA's Vercel project is intentionally limited to static browser assets.
    The FastAPI application requires an independently operated ASGI service.
    """
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        raise RuntimeError(
            "ASTRA's FastAPI backend is not supported on Vercel/serverless runtimes. "
            "Vercel is reserved for the static frontend. Deploy the backend as an "
            "approved external ASGI service; see "
            "docs/FRONTEND_BACKEND_DEPLOYMENT_HANDOVER.md."
        )
