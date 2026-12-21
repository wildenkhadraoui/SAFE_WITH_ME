"""Suricata EVE JSON parser producing normalized security events."""

from __future__ import annotations

import json
from typing import Any

from app.integrations.normalizer import (
    map_suricata_severity,
    parse_timestamp,
    safe_int,
    validate_ip,
)
from app.schemas.telemetry import DataOrigin, NormalizedEventInput


def _extract_records(payload: list[dict[str, Any]] | dict[str, Any] | str) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    # String payload: accept either a JSON array/object or NDJSON (one event per line).
    text = payload.strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return [parsed]
        if isinstance(parsed, list):
            return [item for item in parsed if isinstance(item, dict)]
    except json.JSONDecodeError:
        pass

    records: list[dict[str, Any]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        obj = json.loads(stripped)
        if not isinstance(obj, dict):
            raise ValueError("Suricata EVE line must decode to a JSON object.")
        records.append(obj)
    return records


def parse_suricata_eve(
    payload: list[dict[str, Any]] | dict[str, Any] | str,
    *,
    default_hostname: str | None = None,
    data_origin: DataOrigin = "real",
) -> tuple[list[NormalizedEventInput], list[str]]:
    """Parse Suricata EVE JSON records into normalized events and per-record errors."""
    events: list[NormalizedEventInput] = []
    errors: list[str] = []

    try:
        records = _extract_records(payload)
    except (json.JSONDecodeError, ValueError) as exc:
        return [], [f"Invalid Suricata EVE payload: {exc}"]

    for idx, rec in enumerate(records):
        try:
            event_type = str(rec.get("event_type", "unknown")).lower()
            timestamp = parse_timestamp(rec.get("timestamp"))
            hostname = rec.get("host") or rec.get("in_iface") or default_hostname

            alert = rec.get("alert") if isinstance(rec.get("alert"), dict) else {}
            flow = rec.get("flow") if isinstance(rec.get("flow"), dict) else {}
            dns = rec.get("dns") if isinstance(rec.get("dns"), dict) else {}
            http = rec.get("http") if isinstance(rec.get("http"), dict) else {}

            if event_type == "alert" and alert:
                severity, score = map_suricata_severity(alert.get("severity"))
                description = str(alert.get("signature") or "Suricata IDS alert")
                rule_id = (
                    str(alert.get("signature_id")) if alert.get("signature_id") is not None else None
                )
                category = f"ids_{alert.get('category', 'alert')}".lower().replace(" ", "_")[:80]
            elif event_type == "dns":
                severity, score = "info", 15
                rrname = dns.get("rrname") or "unknown"
                description = f"Suricata DNS {dns.get('type', 'query')}: {rrname}"
                rule_id = None
                category = "network_dns"
            elif event_type == "http":
                severity, score = "info", 15
                description = (
                    f"Suricata HTTP {http.get('http_method', 'REQ')} "
                    f"{http.get('hostname', '')}{http.get('url', '')}"
                ).strip()
                rule_id = None
                category = "network_http"
            else:
                severity, score = "info", 10
                description = f"Suricata {event_type} event"
                rule_id = None
                category = f"network_{event_type}"[:80]

            events.append(
                NormalizedEventInput(
                    timestamp=timestamp,
                    source_system="suricata",
                    hostname=str(hostname) if hostname else None,
                    source_ip=validate_ip(rec.get("src_ip")),
                    destination_ip=validate_ip(rec.get("dest_ip")),
                    source_port=safe_int(rec.get("src_port"), 0, 65535),
                    destination_port=safe_int(rec.get("dest_port"), 0, 65535),
                    protocol=str(rec.get("proto")).upper() if rec.get("proto") else None,
                    event_category=category,
                    description=description,
                    severity=severity,  # type: ignore[arg-type]
                    severity_score=score,
                    rule_id=rule_id,
                    metadata={
                        "event_type": event_type,
                        "flow_id": rec.get("flow_id"),
                        "in_iface": rec.get("in_iface"),
                        "app_proto": rec.get("app_proto"),
                        "flow_pkts_toserver": flow.get("pkts_toserver"),
                        "flow_bytes_toserver": flow.get("bytes_toserver"),
                        "alert_action": alert.get("action"),
                        "alert_category": alert.get("category"),
                    },
                    raw_event=rec,
                    data_origin=data_origin,
                    is_synthetic=data_origin != "real",
                )
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Record {idx}: {exc}")

    return events, errors
