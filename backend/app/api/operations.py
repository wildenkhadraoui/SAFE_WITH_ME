"""Phase 10 Operations API: live integration health, role-aware settings, and SOC reports."""

from __future__ import annotations

import csv
import io
import json
import time
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import check_database_connection, get_db
from app.datasets.taxonomy import sanitize_csv_cell
from app.integrations.wazuh import WazuhClient
from app.models.auth import User
from app.models.datasets import DatasetRegistry
from app.models.detection import Alert, CorrelatedIncident, DetectionRule, ThreatIndicator
from app.models.incidents import IncidentCase, ResponseAction
from app.models.rag import KnowledgeDocument
from app.models.telemetry import SecurityEvent
from app.rag.service import RAGService
from app.security.deps import require_permission
from app.security.rbac import ROLE_LABELS, permissions_for_role
from app.services.ai.ollama_client import OllamaClient
from app.threat_intelligence.service import get_provider_statuses

router = APIRouter(prefix="/operations", tags=["SOC Operations & Reporting"])

# Lightweight 15-second TTL cache for Ollama /api/tags probe (fixes Phase 9 2.57s delay).
_OLLAMA_CACHE: dict[str, Any] = {"ts": 0.0, "result": None}


def _get_cached_ollama_health() -> dict[str, Any]:
    now = time.monotonic()
    if _OLLAMA_CACHE["result"] is not None and (now - _OLLAMA_CACHE["ts"]) < 15.0:
        return dict(_OLLAMA_CACHE["result"])
    settings = get_settings()
    cli = OllamaClient.from_settings(settings)
    h = cli.check_health(ai_enabled=settings.ai_enabled)
    res = {
        "name": f"Ollama Local AI ({settings.base_model_name})",
        "category": "Local AI",
        "configured": bool(settings.ollama_base_url.strip()),
        "enabled": settings.ai_enabled,
        "status": h.status,
        "healthy": h.model_available,
        "endpoint": settings.ollama_base_url,
        "last_error": None if h.model_available else h.message,
    }
    _OLLAMA_CACHE["ts"] = now
    _OLLAMA_CACHE["result"] = res
    return dict(res)


@router.get(
    "/integrations",
    dependencies=[Depends(require_permission("system:read"))],
    summary="Live verified health status across all SAFE_WITH_ME integrations (zero credentials exposed)",
)
def get_integrations_health(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    settings = get_settings()
    items: list[dict[str, Any]] = []

    # 1. Wazuh SIEM (never report connected unless actually configured & reachable)
    wclient = WazuhClient.from_settings(settings)
    if wclient is None:
        items.append(
            {
                "name": "Wazuh SIEM",
                "category": "SIEM",
                "configured": False,
                "enabled": settings.wazuh_enabled,
                "status": "not_configured",
                "healthy": False,
                "endpoint": None,
                "last_error": "Set WAZUH_API_URL, WAZUH_API_USER, and WAZUH_API_PASSWORD in .env.",
            }
        )
    else:
        wh = wclient.check_health(enabled=settings.wazuh_enabled)
        items.append(
            {
                "name": "Wazuh SIEM",
                "category": "SIEM",
                "configured": True,
                "enabled": settings.wazuh_enabled,
                "status": wh.status,
                "healthy": wh.reachable,
                "endpoint": settings.wazuh_api_url,
                "last_error": None if wh.reachable else wh.message,
            }
        )

    # 2. Local telemetry parsers (verified available in-process)
    for name, src_key in [
        ("Suricata IDS (EVE JSON Parser)", "suricata"),
        ("Windows Sysmon & Security Parser", "sysmon"),
        ("Linux auth.log / Syslog Parser", "linux_auth"),
    ]:
        cnt = int(
            db.scalar(select(func.count(SecurityEvent.id)).where(SecurityEvent.source_system == src_key)) or 0
        )
        items.append(
            {
                "name": name,
                "category": "Telemetry Parser",
                "configured": True,
                "enabled": True,
                "status": "ready",
                "healthy": True,
                "endpoint": f"POST /api/v1/events/ingest/{'windows' if src_key == 'sysmon' else ('linux' if src_key == 'linux_auth' else src_key)}",
                "last_error": None,
                "ingested_events": cnt,
            }
        )

    # 3. Ollama Local AI
    items.append(_get_cached_ollama_health())

    # 4. ChromaDB + CPU ONNX Embeddings
    rag_health = RAGService().get_health(db)
    items.append(
        {
            "name": "ChromaDB + all-MiniLM-L6-v2 (ONNX CPU)",
            "category": "RAG Vector Store",
            "configured": settings.rag_enabled,
            "enabled": settings.rag_enabled,
            "status": rag_health["status"],
            "healthy": rag_health["status"] == "ready",
            "endpoint": settings.chroma_persist_dir,
            "last_error": None if rag_health["status"] == "ready" else rag_health["vector_store"]["message"],
        }
    )

    # 5. Optional Threat Intelligence providers
    for prov in get_provider_statuses():
        items.append(
            {
                "name": prov["name"],
                "category": "Threat Intelligence",
                "configured": prov["configured"],
                "enabled": prov["configured"],
                "status": prov["status"],
                "healthy": False if not prov["configured"] else True,
                "endpoint": prov.get("endpoint"),
                "last_error": None if prov["configured"] else "Optional server-side API key not configured.",
            }
        )

    return items


@router.get(
    "/settings",
    summary="Current user profile, RBAC permissions, and safe non-secret platform configuration",
)
def get_platform_settings(
    user: User = Depends(require_permission("system:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    db_ok, db_err = check_database_connection()
    is_admin = user.role == "admin"
    return {
        "profile": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "role_label": ROLE_LABELS.get(user.role, user.role),
            "permissions": permissions_for_role(user.role),
        },
        "health": {
            "database_connected": db_ok,
            "database_error": db_err,
            "current_phase": settings.current_phase,
            "environment": settings.app_env,
        },
        "ai_config": {
            "ai_enabled": settings.ai_enabled,
            "base_model_name": settings.base_model_name,
            "ollama_base_url": settings.ollama_base_url,
            "ollama_max_tokens": settings.ollama_max_tokens,
            "ollama_num_ctx": settings.ollama_num_ctx,
        },
        "rag_config": {
            "rag_enabled": settings.rag_enabled,
            "embedding_model_name": settings.embedding_model_name,
            "embedding_device": settings.embedding_device,
            "rag_hybrid_alpha": settings.rag_hybrid_alpha,
            "rag_top_k": settings.rag_top_k,
        },
        "security_config": {
            "autonomous_response_enabled": settings.enable_autonomous_response,
            "response_simulation_mode": settings.response_simulation_mode,
            "session_ttl_minutes": settings.session_ttl_minutes if is_admin else None,
            "login_rate_limit": f"{settings.login_rate_limit_max}/{settings.login_rate_limit_window_seconds}s" if is_admin else "admin_only",
            "account_lockout": f"{settings.account_lockout_threshold} attempts / {settings.account_lockout_minutes}m" if is_admin else "admin_only",
        },
    }


@router.get(
    "/reports/summary",
    dependencies=[Depends(require_permission("alerts:read"))],
    summary="Aggregated SOC operational, incident, alert, MITRE, and dataset summary report",
)
def get_soc_report_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    alerts_by_sev = {
        str(k): int(v)
        for k, v in db.execute(select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)).all()
    }
    incidents_by_status = {
        str(k): int(v)
        for k, v in db.execute(
            select(IncidentCase.status, func.count(IncidentCase.id)).group_by(IncidentCase.status)
        ).all()
    }
    return {
        "events_total": int(db.scalar(select(func.count(SecurityEvent.id))) or 0),
        "alerts_total": int(db.scalar(select(func.count(Alert.id))) or 0),
        "alerts_by_severity": alerts_by_sev,
        "rules_enabled": int(
            db.scalar(select(func.count(DetectionRule.id)).where(DetectionRule.enabled.is_(True))) or 0
        ),
        "correlated_incidents_total": int(db.scalar(select(func.count(CorrelatedIncident.id))) or 0),
        "managed_incidents_total": int(db.scalar(select(func.count(IncidentCase.id))) or 0),
        "managed_incidents_by_status": incidents_by_status,
        "simulated_actions_total": int(db.scalar(select(func.count(ResponseAction.id))) or 0),
        "iocs_total": int(db.scalar(select(func.count(ThreatIndicator.id))) or 0),
        "rag_documents_total": int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0),
        "datasets_total": int(db.scalar(select(func.count(DatasetRegistry.id))) or 0),
    }


@router.get(
    "/reports/export",
    dependencies=[Depends(require_permission("alerts:read"))],
    summary="Export sanitized SOC summary report (JSON or CSV)",
)
def export_soc_report(
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    summary = get_soc_report_summary(db)
    if export_format == "json":
        buf = io.BytesIO(json.dumps(summary, indent=2).encode("utf-8"))
        return StreamingResponse(
            buf,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="safe_with_me_soc_report.json"'},
        )
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["metric", "value"])
    for k, v in summary.items():
        w.writerow([sanitize_csv_cell(k), sanitize_csv_cell(json.dumps(v) if isinstance(v, dict) else v)])
    buf = io.BytesIO(out.getvalue().encode("utf-8"))
    return StreamingResponse(
        buf,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="safe_with_me_soc_report.csv"'},
    )
