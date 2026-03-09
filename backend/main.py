"""
CredAxis Backend — FastAPI application entry point.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.router import api_router
from core.config import settings
from core.redis_client import close_redis
from utils.logger import get_logger

logger = get_logger(__name__)

# ─── App Factory ─────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="CredAxis Backend",
        description=(
            "Agentic credit decisioning system for corporate loans. "
            "Manages application lifecycle, HITL, version control, and risk scoring orchestration."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # tighten in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routes ───────────────────────────────────────────────────────────────
    app.include_router(api_router, prefix="/api/v1")

    # ── Lifecycle ────────────────────────────────────────────────────────────
    @app.on_event("startup")
    async def _startup() -> None:
        import os
        # ── LangSmith tracing ─────────────────────────────────────────────
        if settings.LANGCHAIN_API_KEY and settings.LANGCHAIN_TRACING_V2:
            os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
            os.environ["LANGCHAIN_ENDPOINT"] = settings.LANGCHAIN_ENDPOINT
            logger.info(f"LangSmith tracing enabled → project '{settings.LANGCHAIN_PROJECT}'")
        else:
            logger.info("LangSmith tracing disabled (set LANGCHAIN_API_KEY + LANGCHAIN_TRACING_V2=true to enable)")
        logger.info("CredAxis backend starting up...")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        logger.info("CredAxis backend shutting down...")
        await close_redis()

    # ── Global exception handler ─────────────────────────────────────────────
    @app.exception_handler(Exception)
    async def _global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(f"Unhandled exception on {request.url}: {exc}")
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred.", "error": str(exc)},
        )

    return app


app = create_app()
