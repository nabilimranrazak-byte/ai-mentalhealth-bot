from pathlib import Path
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi import FastAPI, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from collections import deque
from typing import Dict, Deque
import time

from .db import Base, engine, get_db


from .routers import chatbot as chatbot_router
from .routers import mood as mood_router
from .routers import speech
from .routers import auth as auth_router


# --------------------------------------------------
# App
# --------------------------------------------------
app = FastAPI(title="BOBA Backend", version="2.0.0")


# --------------------------------------------------
# CORS (Vite dev)
# --------------------------------------------------
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# DB (dev convenience)
# --------------------------------------------------
Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# Rate Limiter (chat only)
# --------------------------------------------------
RATE_WINDOW_SEC = 60
RATE_MAX_REQS = 10
_rate_buckets: Dict[str, Deque[float]] = {}


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    # Let CORS preflight pass through
    if request.method == "OPTIONS":
        return await call_next(request)

    # Apply limit ONLY to chat endpoints
    if request.url.path.startswith(("/chat/text", "/chat/voice")):
        key = request.client.host if request.client else "unknown"
        now = time.time()
        q = _rate_buckets.setdefault(key, deque())

        # drop timestamps outside the window
        while q and (now - q[0]) > RATE_WINDOW_SEC:
            q.popleft()

        if len(q) >= RATE_MAX_REQS:
            return JSONResponse(
                {"detail": "Too many requests, please slow down."},
                status_code=429,
            )

        q.append(now)

    return await call_next(request)


# --------------------------------------------------
# Routers
# --------------------------------------------------
app.include_router(auth_router.router)
app.include_router(speech.router)

app.include_router(chatbot_router.router)
app.include_router(mood_router.router)


# --------------------------------------------------

app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in [*ALLOWED_ORIGINS, str(request.base_url).rstrip("/")]:
        return JSONResponse({"detail": "Unsupported origin"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


ui = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if ui.is_dir():
    app.mount("/", StaticFiles(directory=ui, html=True))
