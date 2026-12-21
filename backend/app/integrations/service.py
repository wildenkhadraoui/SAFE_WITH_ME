"""Event ingestion, agent upsert, deduplication, and audit logging service."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.normalizer import compute_event_hash
from app.models.foundation import AuditLog
from app.models.telemetry import Agent, SecurityEvent
from app.schemas.telemetry import DataOrigin, IngestionResult, NormalizedEventInput


def _as_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def upsert_agent(
    db: Session,
    *,
    hostname: str,
    source_system: str,
    is_synthetic: bool = False,
    external_id: str | None = None,
    ip_address: str | None = None,
    os_name: str | None = None,
    os_version: str | None = None,
    status: str = "active",
    last_seen_at=None,
    metadata: dict | None = None,
) -> Agent:
    """Insert or update an endpoint agent keyed by hostname."""
    normalized_host = hostname.strip().lower()
    existing = db.scalar(select(Agent).where(Agent.hostname == normalized_host))
    if existing:
        if external_id:
            existing.external_id = external_id
        if ip_address:
            existing.ip_address = ip_address
        if os_name:
            existing.os_name = os_name
        if os_version:
            existing.os_version = os_version
        existing.status = status
        if last_seen_at is not None and (
            existing.last_seen_at is None or _as_utc(last_seen_at) > _as_utc(existing.last_seen_at)
        ):
            existing.last_seen_at = _as_utc(last_seen_at)
        if metadata:
            existing.agent_metadata = {**(existing.agent_metadata or {}), **metadata}
        return existing

    agent = Agent(
        external_id=external_id,
        name=hostname.strip(),
        hostname=normalized_host,
        ip_address=ip_address,
        os_name=os_name,
        os_version=os_version,
        source_system=source_system.strip().lower(),
        status=status,
        last_seen_at=last_seen_at,
        is_synthetic=is_synthetic,
        agent_metadata=metadata or {},
    )
    db.add(agent)
    db.flush()
    return agent


def ingest_normalized_events(
    db: Session,
    events: list[NormalizedEventInput],
    *,
    source_system: str,
    data_origin: DataOrigin = "real",
    actor: str = "api_ingest",
    parse_errors: list[str] | None = None,
) -> IngestionResult:
    """Persist normalized events with deterministic deduplication and audit trail."""
    errors = list(parse_errors or [])
    ingested_ids: list[str] = []
    duplicates = 0

    for item in events:
        origin: DataOrigin = item.data_origin if data_origin == "real" else data_origin
        is_synthetic = item.is_synthetic or origin != "real"
        raw_event = item.raw_event or item.model_dump(mode="json", exclude={"raw_event"})

        event_hash = compute_event_hash(
            timestamp=item.timestamp,
            source_system=item.source_system,
            hostname=item.hostname,
            source_ip=item.source_ip,
            destination_ip=item.destination_ip,
            rule_id=item.rule_id,
            event_category=item.event_category,
            description=item.description,
            data_origin=origin,
            raw_event=raw_event,
        )

        existing = db.scalar(select(SecurityEvent.id).where(SecurityEvent.event_hash == event_hash))
        if existing is not None:
            duplicates += 1
            continue

        agent_id: str | None = None
        if item.hostname:
            agent = upsert_agent(
                db,
                hostname=item.hostname,
                source_system=item.source_system,
                is_synthetic=is_synthetic,
                ip_address=item.metadata.get("wazuh_agent_ip") if isinstance(item.metadata, dict) else None,
                last_seen_at=item.timestamp,
            )
            agent_id = agent.id

        event = SecurityEvent(
            event_hash=event_hash,
            agent_id=agent_id,
            timestamp=item.timestamp,
            source_system=item.source_system,
            hostname=item.hostname.strip().lower() if item.hostname else None,
            source_ip=item.source_ip,
            destination_ip=item.destination_ip,
            source_port=item.source_port,
            destination_port=item.destination_port,
            protocol=item.protocol,
            username=item.username,
            process_name=item.process_name,
            process_id=item.process_id,
            event_category=item.event_category,
            description=item.description,
            severity=item.severity,
            severity_score=item.severity_score,
            rule_id=item.rule_id,
            mitre_info=item.mitre_info,
            event_metadata=item.metadata,
            raw_event=raw_event,
            data_origin=origin,
            is_synthetic=is_synthetic,
        )
        db.add(event)
        db.flush()
        ingested_ids.append(event.id)

    db.add(
        AuditLog(
            actor=actor,
            action="events.ingest",
            resource_type="security_events",
            outcome="success" if not errors else "partial",
            details=(
                f"source={source_system} origin={data_origin} "
                f"ingested={len(ingested_ids)} duplicates={duplicates} rejected={len(errors)}"
            ),
        )
    )
    db.commit()

    return IngestionResult(
        source_system=source_system,
        data_origin=data_origin,
        received=len(events) + len(errors),
        ingested=len(ingested_ids),
        duplicates_skipped=duplicates,
        rejected=len(errors),
        errors=errors,
        event_ids=ingested_ids,
    )
