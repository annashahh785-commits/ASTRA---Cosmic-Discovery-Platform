


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.discovery import router as discovery_router
from app.api.routes.chat import router as chat_router


app = FastAPI(title="ASTRA - Cosmic Mystery Lab")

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
