from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import certify as certify_api
from .api import manifest as manifest_api
from .api import otp as otp_api
from .api import pubkey as pubkey_api
from .api import verify as verify_api
from .crypto import pqc
from .db import SessionLocal, init_db
from .crypto import keystore
from .settings import get_settings


def _static_dir() -> Path | None:
    """Locate the prebuilt frontend (``frontend/out``) relative to repo root."""

    here = Path(__file__).resolve()
    for ancestor in (here.parent, *here.parents):
        candidate = ancestor / "frontend" / "out"
        if candidate.is_dir() and (candidate / "index.html").exists():
            return candidate
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with SessionLocal() as session:
        await keystore.ensure_active_key(session)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Truster", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    async def health() -> dict:
        return {
            "status": "ok",
            "pqc_alg": pqc.algorithm_name(),
            "is_post_quantum": pqc.is_post_quantum(),
        }

    app.include_router(certify_api.router)
    app.include_router(verify_api.router)
    app.include_router(otp_api.router)
    app.include_router(pubkey_api.router)
    app.include_router(manifest_api.router)

    static = _static_dir()
    if static is not None:
        # Mount last so /api/* routes take precedence. html=True makes the
        # mount serve <dir>/index.html for directory paths, matching the
        # `trailingSlash: true` export from Next.js.
        app.mount("/", StaticFiles(directory=str(static), html=True), name="frontend")

    return app


app = create_app()
