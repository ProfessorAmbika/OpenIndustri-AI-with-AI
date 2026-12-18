"""OpenIndustri-AI FastAPI application."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import REPO_DIR, Settings, get_settings
from .errors import install_error_handlers
from .ai.llm import make_provider
from .ai.narrator import Narrator
from .routers import admin, ai, auth, catalogue, profile, sessions
from .seed import initialise


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialise(settings)
        yield

    app = FastAPI(title="OpenIndustri-AI API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    # Optional LLM narrator for the AI agents (disabled unless OI_AI_PROVIDER is set).
    app.state.ai_narrator = Narrator(
        make_provider(settings.ai_provider, settings.ai_model, settings.ai_base_url, settings.ai_api_key, settings.ai_timeout_seconds),
        REPO_DIR,
    )
    install_error_handlers(app)
    for r in (auth.router, profile.router, catalogue.router, sessions.router, admin.router, ai.router, ai.admin_router):
        app.include_router(r)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = create_app()
