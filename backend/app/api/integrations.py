"""Integration health and sync endpoints (Wazuh SIEM)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.integrations.service import upsert_agent
from app.integrations.wazuh import WazuhClient
from app.models.foundation import AuditLog
from app.schemas.telemetry import WazuhCheckResponse
from app.security.deps import require_permission

router = APIRouter(
    prefix="/integrations",
    tags=["Integrations"],
    dependencies=[Depends(require_permission("agents:manage"))],
)


@router.post(
    "/wazuh/check",
    response_model=WazuhCheckResponse,
    summary="Check live Wazuh Manager API connectivity",
)
def check_wazuh() -> WazuhCheckResponse:
    settings = get_settings()
    client = WazuhClient.from_settings(settings)
    if client is None:
        return WazuhCheckResponse(
            configured=False,
            enabled=settings.wazuh_enabled,
            reachable=False,
            status="not_configured",
            message=(
                "Set WAZUH_API_URL, WAZUH_API_USER, and WAZUH_API_PASSWORD in .env "
                "to enable live Wazuh checks."
            ),
        )
    return client.check_health(enabled=settings.wazuh_enabled)


@router.post(
    "/wazuh/sync-agents",
    summary="Sync registered agents from a live Wazuh Manager",
)
def sync_wazuh_agents(db: Session = Depends(get_db)) -> dict[str, int | str]:
    settings = get_settings()
    if not settings.wazuh_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wazuh integration is disabled (WAZUH_ENABLED=false).",
        )
    client = WazuhClient.from_settings(settings)
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wazuh API credentials are not configured.",
        )
    try:
        items = client.list_agents(limit=500)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to retrieve Wazuh agents: {exc.__class__.__name__}",
        ) from exc

    synced = 0
    for item in items:
        name = item.get("name")
        if not name:
            continue
        os_info = item.get("os") if isinstance(item.get("os"), dict) else {}
        upsert_agent(
            db,
            hostname=str(name),
            external_id=str(item.get("id")) if item.get("id") is not None else None,
            ip_address=item.get("ip"),
            os_name=os_info.get("name"),
            os_version=os_info.get("version"),
            source_system="wazuh",
            status=str(item.get("status", "unknown")).lower(),
            last_seen_at=datetime.now(UTC),
            is_synthetic=False,
            metadata={"wazuh_group": item.get("group")},
        )
        synced += 1

    db.add(
        AuditLog(
            actor="api_sync",
            action="wazuh.sync_agents",
            resource_type="agents",
            outcome="success",
            details=f"synced={synced}",
        )
    )
    db.commit()
    return {"status": "synced", "agents_synced": synced}
