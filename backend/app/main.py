"""FastAPI entrypoint for SAFE_WITH_ME backend."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.security.middleware import (
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
    register_safe_exception_handlers,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(debug=settings.app_debug, log_format=settings.log_format)
    prod_errors = settings.validate_production_readiness()
    if prod_errors:
        joined = "; ".join(prod_errors)
        logger.critical("Unsafe production configuration detected: %s", joined)
        raise RuntimeError(f"Production configuration validation failed: {joined}")
    logger.info(
        "Starting %s v%s (%s, env=%s, autonomous_response=%s, simulation_mode=%s)",
        settings.app_name,
        settings.app_version,
        settings.current_phase,
        settings.app_env,
        settings.enable_autonomous_response,
        settings.response_simulation_mode,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Application factory for testing and production serving."""
    settings = get_settings()
    show_docs = settings.enable_api_docs and settings.app_env != "production"
    app = FastAPI(
        title=settings.app_full_title,
        version=settings.app_version,
        description=(
            "Modular AI-powered Security Operations, threat detection, and reproducible "
            "Qwen LoRA/QLoRA vs RAG research platform."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json" if show_docs else None,
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-AI-API-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    register_safe_exception_handlers(app)

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/", tags=["Root"])
    def root() -> dict[str, str]:
        return {
            "app": settings.app_name,
            "title": settings.app_full_title,
            "phase": settings.current_phase,
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health",
        }

    return app


app = create_app()
