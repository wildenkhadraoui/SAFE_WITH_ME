"""System status and module readiness API endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.database.session import SessionLocal, check_database_connection
from app.models.detection import Alert, CorrelatedIncident, ThreatIndicator
from app.models.rag import KnowledgeDocument
from app.models.telemetry import Agent, SecurityEvent
from app.schemas.system import (
    IntegrationSummary,
    ModuleStatus,
    PlatformMetrics,
    SafetyGuardrails,
    SystemStatusResponse,
)

router = APIRouter(prefix="/system", tags=["System"])


def _read_live_counts() -> tuple[int, int, int, int, int, int, int, int, int, int, int, int, int]:
    """Return live database counts strictly from persisted tables."""
    db = SessionLocal()
    try:
        total_events = int(db.scalar(select(func.count(SecurityEvent.id))) or 0)
        real_events = int(
            db.scalar(
                select(func.count(SecurityEvent.id)).where(SecurityEvent.is_synthetic.is_(False))
            )
            or 0
        )
        synthetic_events = total_events - real_events
        active_agents = int(db.scalar(select(func.count(Agent.id))) or 0)
        active_alerts = int(
            db.scalar(select(func.count(Alert.id)).where(Alert.status.in_(["open", "investigating"])))
            or 0
        )
        sev_rows = db.execute(
            select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)
        ).all()
        sev_map = {str(sev).lower(): int(cnt) for sev, cnt in sev_rows if sev is not None}
        alerts_critical = sev_map.get("critical", 0)
        alerts_high = sev_map.get("high", 0)
        alerts_medium = sev_map.get("medium", 0)
        alerts_low = sev_map.get("low", 0)
        open_incidents = int(
            db.scalar(
                select(func.count(CorrelatedIncident.id)).where(
                    CorrelatedIncident.status == "open"
                )
            )
            or 0
        )
        critical_incidents = int(
            db.scalar(
                select(func.count(CorrelatedIncident.id)).where(
                    CorrelatedIncident.severity == "critical"
                )
            )
            or 0
        )
        iocs_indexed = int(db.scalar(select(func.count(ThreatIndicator.id))) or 0)
        rag_docs = int(
            db.scalar(
                select(func.count(KnowledgeDocument.id)).where(
                    KnowledgeDocument.status == "indexed"
                )
            )
            or 0
        )
        return (
            total_events,
            real_events,
            synthetic_events,
            active_agents,
            active_alerts,
            alerts_critical,
            alerts_high,
            alerts_medium,
            alerts_low,
            open_incidents,
            critical_incidents,
            iocs_indexed,
            rag_docs,
        )
    except SQLAlchemyError:
        return 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    finally:
        db.close()


@router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="Aggregated platform status and module availability",
)
def get_system_status() -> SystemStatusResponse:
    """Return honest platform status backed by real database counts."""
    settings = get_settings()
    db_ok, db_error = check_database_connection()

    total_events = 0
    real_events = 0
    synthetic_events = 0
    active_agents = 0
    active_alerts = 0
    alerts_critical = 0
    alerts_high = 0
    alerts_medium = 0
    alerts_low = 0
    open_incidents = 0
    critical_incidents = 0
    iocs_indexed = 0
    rag_docs = 0
    if db_ok:
        (
            total_events,
            real_events,
            synthetic_events,
            active_agents,
            active_alerts,
            alerts_critical,
            alerts_high,
            alerts_medium,
            alerts_low,
            open_incidents,
            critical_incidents,
            iocs_indexed,
            rag_docs,
        ) = _read_live_counts()

    modules = [
        ModuleStatus(
            key="foundation",
            name="Core Platform & Health API",
            phase="Phase 1",
            status="active",
            details="FastAPI service, safety guardrails, SQLAlchemy 2.0 & Alembic migrations.",
        ),
        ModuleStatus(
            key="integrations",
            name="Telemetry Ingestion (Wazuh / Sysmon / Suricata / Linux)",
            phase="Phase 2",
            status="active",
            details=(
                "Normalized event schema, deduplication, multi-source parsers, "
                "Wazuh client, and Events Explorer API active."
            ),
        ),
        ModuleStatus(
            key="detection",
            name="Detection, Correlation, Risk Scoring, MITRE & Threat Intel",
            phase="Phase 3",
            status="active",
            details=(
                "7 configurable rules, deduplicated alerts, Union-Find correlation, "
                "explainable 0-100 EGAP risk scoring, verified MITRE mappings, and local IOC store active."
            ),
        ),
        ModuleStatus(
            key="ai_baseline",
            name="Baseline Local AI (Qwen2.5:1.5B via Ollama)",
            phase="Phase 4",
            status="active" if settings.ai_enabled else "not_configured",
            details=(
                f"Local Ollama runtime at {settings.ollama_base_url} using model {settings.base_model_name}. "
                "Advisory only; evidence separated from interpretation."
            ),
        ),
        ModuleStatus(
            key="rag",
            name="RAG Knowledge Base (ChromaDB + all-MiniLM-L6-v2)",
            phase="Phase 5",
            status="active" if settings.rag_enabled else "not_configured",
            details=(
                f"Persistent ChromaDB ({settings.chroma_collection_name}), CPU embeddings "
                f"({settings.embedding_model_name}), hybrid vector+keyword search, and citations."
            ),
        ),
        ModuleStatus(
            key="dataset_finetune",
            name="Dataset Engineering (Hugging Face & Evaluation)",
            phase="Phase 6",
            status="active",
            details=(
                "Provenance-tracked dataset registry, multi-format importer, label taxonomy, "
                "quality profiling, leakage-free splitting, and detection-rule evaluation active."
            ),
        ),
        ModuleStatus(
            key="finetuning",
            name="LoRA / QLoRA Fine-Tuning Pipeline",
            phase="Phases 7 / 12",
            status="not_configured",
            details="Feasibility study complete; fine-tuning deferred (train=2 examples). No adapter trained.",
        ),
        ModuleStatus(
            key="evaluation",
            name="RAG & AI Security Evaluation",
            phase="Phases 7 / 12 / 12.1",
            status="active",
            details=(
                "Append-only RAG optimization, compact v2 prompt benchmarks, and 30-case "
                "Security v3 suite active. No fine-tuned adapter A/B comparison yet."
            ),
        ),
        ModuleStatus(
            key="response",
            name="Auth, RBAC, SOC Ops & Release Engineering",
            phase="Phases 8–16",
            status="active",
            details=(
                "bcrypt auth, 4-role RBAC, incident lifecycle, Integrations, Settings, "
                "simulation-only response, Playwright E2E, and audit logging active."
            ),
        ),
    ]

    wazuh_configured = bool(
        settings.wazuh_api_url.strip()
        and settings.wazuh_api_user.strip()
        and settings.wazuh_api_password
    )

    integrations = [
        IntegrationSummary(
            name="Wazuh SIEM",
            category="SIEM",
            enabled=settings.wazuh_enabled,
            configured=wazuh_configured,
            status=(
                "active"
                if (settings.wazuh_enabled and wazuh_configured)
                else ("disabled" if wazuh_configured else "not_configured")
            ),
        ),
        IntegrationSummary(
            name="Suricata IDS (EVE Parser)",
            category="IDS",
            enabled=True,
            configured=True,
            status="active",
        ),
        IntegrationSummary(
            name="Sysmon / Windows Security Parser",
            category="Endpoint",
            enabled=True,
            configured=True,
            status="active",
        ),
        IntegrationSummary(
            name="Linux auth.log / Syslog Parser",
            category="Endpoint",
            enabled=True,
            configured=True,
            status="active",
        ),
        IntegrationSummary(
            name=f"Ollama ({settings.base_model_name})",
            category="AI Runtime",
            enabled=settings.ai_enabled,
            configured=bool(settings.ollama_base_url.strip()),
            status="configured" if settings.ai_enabled else "disabled",
        ),
        IntegrationSummary(
            name="VirusTotal API (Optional)",
            category="Threat Intel",
            enabled=settings.virustotal_configured,
            configured=settings.virustotal_configured,
            status="configured" if settings.virustotal_configured else "not_configured",
        ),
        IntegrationSummary(
            name="AbuseIPDB API (Optional)",
            category="Threat Intel",
            enabled=settings.abuseipdb_configured,
            configured=settings.abuseipdb_configured,
            status="configured" if settings.abuseipdb_configured else "not_configured",
        ),
        IntegrationSummary(
            name="AlienVault OTX API (Optional)",
            category="Threat Intel",
            enabled=settings.otx_configured,
            configured=settings.otx_configured,
            status="configured" if settings.otx_configured else "not_configured",
        ),
    ]

    adapter_configured = bool(settings.finetuned_adapter_path.strip()) and Path(
        settings.finetuned_adapter_path.strip()
    ).exists()
    experiment_status = "completed" if adapter_configured else "no_active_comparison"

    return SystemStatusResponse(
        app_name=settings.app_name,
        app_full_title=settings.app_full_title,
        version=settings.app_version,
        environment=settings.app_env,
        current_phase=settings.current_phase,
        database_connected=db_ok,
        database_error=db_error,
        safety=SafetyGuardrails(
            autonomous_response_enabled=settings.enable_autonomous_response,
            simulation_mode=settings.response_simulation_mode,
        ),
        metrics=PlatformMetrics(
            security_events=total_events,
            real_events=real_events,
            synthetic_events=synthetic_events,
            active_agents=active_agents,
            active_alerts=active_alerts,
            alerts_critical=alerts_critical,
            alerts_high=alerts_high,
            alerts_medium=alerts_medium,
            alerts_low=alerts_low,
            open_incidents=open_incidents,
            critical_incidents=critical_incidents,
            iocs_indexed=iocs_indexed,
            rag_documents=rag_docs,
        ),
        modules=modules,
        integrations=integrations,
        ai_experiment_status=experiment_status,
        timestamp_utc=datetime.now(UTC),
    )
