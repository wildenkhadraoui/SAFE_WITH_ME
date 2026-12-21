"""Health check and cached dependency monitoring endpoints."""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.database.session import check_database_connection
from app.rag.embeddings import get_embedding_provider
from app.rag.vector_store import get_vector_store
from app.schemas.system import HealthResponse, ReadinessResponse
from app.services.ai.ollama_client import OllamaClient

router = APIRouter(prefix="/health", tags=["Health"])

# Cache expensive external dependency probes (Ollama/RAG) for 15 seconds.
_DEPS_CACHE: dict[str, Any] = {"ts": 0.0, "payload": None}
_DEPS_CACHE_TTL_SECONDS = 15.0


def _check_storage_dir(path_str: str) -> dict[str, Any]:
    path = Path(path_str)
    exists = path.exists()
    writable = os.access(path, os.W_OK) if exists else os.access(path.parent if path.parent.exists() else Path("."), os.W_OK)
    if exists and writable:
        return {"status": "healthy", "detail": "Directory present and writable."}
    if not exists and writable:
        return {"status": "degraded", "detail": "Directory not yet created (parent is writable)."}
    return {"status": "unavailable", "detail": "Storage directory is not writable."}


@router.get("", response_model=HealthResponse, summary="Backend liveness check")
def health_check() -> HealthResponse:
    """Confirm the FastAPI process is running."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        phase=settings.current_phase,
        timestamp_utc=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness check including PostgreSQL connectivity",
)
def readiness_check(response: Response) -> ReadinessResponse:
    """Check whether required backend dependencies (database) are reachable."""
    settings = get_settings()
    db_ok, db_error = check_database_connection()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    safe_error = (
        ("Database unavailable" if settings.app_env == "production" else db_error)
        if not db_ok
        else None
    )
    return ReadinessResponse(
        status="ready" if db_ok else "degraded",
        database_connected=db_ok,
        database_error=safe_error,
        timestamp_utc=datetime.now(UTC),
    )


@router.get(
    "/dependencies",
    summary="Cached truthful health summary across all runtime dependencies (no secrets)",
)
def dependencies_health() -> dict[str, Any]:
    """Report healthy | degraded | unavailable | not_configured across 8 dependencies."""
    now = time.monotonic()
    if _DEPS_CACHE["payload"] is not None and (now - _DEPS_CACHE["ts"]) < _DEPS_CACHE_TTL_SECONDS:
        cached = dict(_DEPS_CACHE["payload"])
        cached["cached"] = True
        return cached

    settings = get_settings()
    db_ok, db_error = check_database_connection()
    safe_db_error = (
        ("Database unavailable" if settings.app_env == "production" else db_error)
        if not db_ok
        else None
    )

    # Ollama & configured model check (uses configured timeout; cached 15s)
    if not settings.ai_enabled:
        ollama_dep = {"status": "not_configured", "detail": "AI disabled by configuration."}
        model_dep = {"status": "not_configured", "detail": "AI disabled by configuration."}
    elif not settings.ollama_base_url.strip():
        ollama_dep = {"status": "not_configured", "detail": "OLLAMA_BASE_URL is not set."}
        model_dep = {"status": "not_configured", "detail": "OLLAMA_BASE_URL is not set."}
    else:
        cli = OllamaClient.from_settings(settings)
        h = cli.check_health(ai_enabled=settings.ai_enabled)
        ollama_dep = {
            "status": "healthy" if h.reachable else "unavailable",
            "detail": "Reachable." if h.reachable else h.message,
        }
        if not h.reachable:
            model_dep = {"status": "unavailable", "detail": f"Runtime unreachable ({settings.base_model_name})."}
        elif h.model_available:
            model_dep = {"status": "healthy", "detail": f"Model '{settings.base_model_name}' available."}
        else:
            model_dep = {"status": "degraded", "detail": f"Model '{settings.base_model_name}' not pulled."}

    # ChromaDB & embedding model check
    if not settings.rag_enabled:
        chroma_dep = {"status": "not_configured", "detail": "RAG disabled by configuration."}
        embed_dep = {"status": "not_configured", "detail": "RAG disabled by configuration."}
    else:
        try:
            vs = get_vector_store(settings).health()
            emb = get_embedding_provider(settings).health()
            chroma_dep = {
                "status": "healthy" if vs.available else "unavailable",
                "detail": vs.message or vs.status,
            }
            embed_dep = {
                "status": "healthy" if emb.available else "degraded",
                "detail": emb.message or emb.status,
            }
        except Exception:
            chroma_dep = {"status": "unavailable", "detail": "Vector store probe failed."}
            embed_dep = {"status": "unavailable", "detail": "Embedding probe failed."}

    deps: dict[str, dict[str, Any]] = {
        "api": {"status": "healthy", "detail": f"{settings.app_name} v{settings.app_version} running."},
        "postgresql": {
            "status": "healthy" if db_ok else "unavailable",
            "detail": "Connected." if db_ok else (safe_db_error or "Database unavailable."),
        },
        "ollama": ollama_dep,
        "ai_model": model_dep,
        "chromadb": chroma_dep,
        "embedding_model": embed_dep,
        "dataset_storage": _check_storage_dir(settings.dataset_storage_dir),
        "upload_storage": _check_storage_dir(settings.rag_upload_dir),
    }

    if not db_ok:
        overall = "unavailable"
    elif all(d["status"] == "healthy" for d in deps.values()):
        overall = "healthy"
    else:
        overall = "degraded"

    payload: dict[str, Any] = {
        "overall_status": overall,
        "dependencies": deps,
        "checked_at_utc": datetime.now(UTC).isoformat(),
        "cached": False,
        "cache_ttl_seconds": _DEPS_CACHE_TTL_SECONDS,
    }
    _DEPS_CACHE["ts"] = time.monotonic()
    _DEPS_CACHE["payload"] = payload
    return dict(payload)
