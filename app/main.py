import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.connection import init_database
from app.api.routes.discovery import router as discovery_router
from app.api.routes.chat import router as chat_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    yield


app = FastAPI(title="ASTRA - Cosmic Mystery Lab", lifespan=lifespan)

local_origins = [
    "http://127.0.0.1:5501",
    "http://localhost:5501",
    "http://127.0.0.1:8765",
    "http://localhost:8765",
]
configured_origins = [
    origin.strip()
    for origin in os.getenv("ASTRA_FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
allowed_origins = list(dict.fromkeys(local_origins + configured_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-ASTRA-REFRESH-TOKEN"],
)

app.include_router(discovery_router)
app.include_router(chat_router)
