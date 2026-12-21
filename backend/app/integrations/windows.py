"""Windows Sysmon and Security Event Log parsers."""

from __future__ import annotations

import json
from typing import Any

from app.integrations.normalizer import (
    parse_timestamp,
    safe_int,
    validate_ip,
)
from app.schemas.telemetry import DataOrigin, NormalizedEventInput

# Mapping of well-known Sysmon and Windows Security Event IDs to normalized metadata.
WINDOWS_EVENT_CATALOG: dict[int, tuple[str, str, int, str]] = {
    # Sysmon
    1: ("process_creation", "medium", 40, "Sysmon Process Create"),
    3: ("network_connection", "info", 20, "Sysmon Network Connection"),
    7: ("image_loaded", "info", 15, "Sysmon Image Loaded"),
    11: ("file_modification", "low", 30, "Sysmon File Create"),
    13: ("registry_modification", "medium", 45, "Sysmon Registry Value Set"),
    22: ("network_dns", "info", 15, "Sysmon DNS Query"),
    # Windows Security Event Log
    4624: ("authentication_success", "info", 15, "Windows Logon Success"),
    4625: ("authentication_failure", "medium", 55, "Windows Failed Logon"),
    4648: ("authentication_explicit_cred", "medium", 50, "Windows Explicit Credential Logon"),
    4688: ("process_creation", "low", 30, "Windows Process Created"),
    4698: ("persistence_scheduled_task", "high", 75, "Windows Scheduled Task Created"),
    4720: ("account_created", "medium", 60, "Windows User Account Created"),
}

SUSPICIOUS_PS_TOKENS = (
    "-enc ",
    "-encodedcommand",
    "frombase64string",
    "iex(",
    "invoke-expression",
    "downloadstring",
    "bypass",
    "-w hidden",
    "-windowstyle hidden",
)


def _extract_records(payload: list[dict[str, Any]] | dict[str, Any] | str) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    text = payload.strip()
    if not text:
        return []
    parsed = json.loads(text)
    if isinstance(parsed, dict):
        return [parsed]
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    raise ValueError("Windows event payload must be a JSON object or array.")


def _get_field(rec: dict[str, Any], *keys: str) -> Any:
    """Lookup field across top-level dict, nested `EventData`, or `data.win.eventdata`."""
    sources: list[dict[str, Any]] = [rec]
    if isinstance(rec.get("EventData"), dict):
        sources.append(rec["EventData"])
    if isinstance(rec.get("win"), dict) and isinstance(rec["win"].get("eventdata"), dict):
        sources.append(rec["win"]["eventdata"])
    if isinstance(rec.get("data"), dict):
        win = rec["data"].get("win")
        if isinstance(win, dict) and isinstance(win.get("eventdata"), dict):
            sources.append(win["eventdata"])

    for src in sources:
        for key in keys:
            if key in src and src[key] not in (None, ""):
                return src[key]
    return None


def parse_windows_events(
    payload: list[dict[str, Any]] | dict[str, Any] | str,
    *,
    default_hostname: str | None = None,
    data_origin: DataOrigin = "real",
) -> tuple[list[NormalizedEventInput], list[str]]:
    """Parse Windows Sysmon or Security Event Log JSON records."""
    events: list[NormalizedEventInput] = []
    errors: list[str] = []

    try:
        records = _extract_records(payload)
    except (json.JSONDecodeError, ValueError) as exc:
        return [], [f"Invalid Windows event payload: {exc}"]

    for idx, rec in enumerate(records):
        try:
            event_id = safe_int(
                rec.get("EventID")
                or rec.get("event_id")
                or (rec.get("win", {}).get("system", {}).get("eventID") if isinstance(rec.get("win"), dict) else None)
            )
            channel = str(
                rec.get("Channel")
                or rec.get("channel")
                or (rec.get("win", {}).get("system", {}).get("channel") if isinstance(rec.get("win"), dict) else "")
                or ""
            ).lower()
            is_sysmon = "sysmon" in channel or event_id in {1, 3, 7, 11, 13, 22}
            source_system = "sysmon" if is_sysmon else "windows_security"

            raw_ts = (
                rec.get("UtcTime")
                or rec.get("TimeCreated")
                or rec.get("timestamp")
                or _get_field(rec, "UtcTime")
            )
            timestamp = parse_timestamp(raw_ts)

            hostname = (
                rec.get("Computer")
                or rec.get("hostname")
                or _get_field(rec, "Computer")
                or default_hostname
            )
            username = _get_field(rec, "User", "TargetUserName", "SubjectUserName", "username")
            process_name = _get_field(
                rec, "Image", "NewProcessName", "ProcessName", "process_name"
            )
            process_id = safe_int(_get_field(rec, "ProcessId", "NewProcessId", "process_id"), 0)
            command_line = str(_get_field(rec, "CommandLine", "ProcessCommandLine") or "")
            source_ip = validate_ip(_get_field(rec, "SourceIp", "IpAddress", "src_ip"))
            dest_ip = validate_ip(_get_field(rec, "DestinationIp", "dest_ip"))
            source_port = safe_int(_get_field(rec, "SourcePort", "IpPort", "src_port"), 0, 65535)
            dest_port = safe_int(_get_field(rec, "DestinationPort", "dest_port"), 0, 65535)
            protocol = _get_field(rec, "Protocol", "proto")
            target_file = _get_field(rec, "TargetFilename", "TargetObject")

            category, severity, score, label = WINDOWS_EVENT_CATALOG.get(
                event_id or -1,
                ("windows_event", "info", 15, f"Windows Event {event_id or 'Unknown'}"),
            )

            # Elevate suspicious PowerShell execution indicators accurately.
            cmd_lower = command_line.lower()
            proc_lower = str(process_name or "").lower()
            if (
                "powershell" in proc_lower or "pwsh" in proc_lower
            ) and any(token in cmd_lower for token in SUSPICIOUS_PS_TOKENS):
                category = "suspicious_powershell"
                severity = "high"
                score = 80
                label = "Suspicious PowerShell execution"

            desc_parts = [label]
            if event_id is not None:
                desc_parts.append(f"(EventID {event_id})")
            if process_name:
                desc_parts.append(f"process={process_name}")
            if command_line:
                desc_parts.append(f"cmd={command_line[:240]}")
            elif target_file:
                desc_parts.append(f"target={target_file}")
            elif source_ip:
                desc_parts.append(f"src={source_ip}")

            events.append(
                NormalizedEventInput(
                    timestamp=timestamp,
                    source_system=source_system,
                    hostname=str(hostname) if hostname else None,
                    source_ip=source_ip,
                    destination_ip=dest_ip,
                    source_port=source_port,
                    destination_port=dest_port,
                    protocol=str(protocol).upper() if protocol else None,
                    username=str(username) if username else None,
                    process_name=str(process_name) if process_name else None,
                    process_id=process_id,
                    event_category=category,
                    description=" ".join(desc_parts),
                    severity=severity,  # type: ignore[arg-type]
                    severity_score=score,
                    rule_id=f"{source_system.upper()}-{event_id}" if event_id is not None else None,
                    metadata={
                        "event_id": event_id,
                        "channel": channel or None,
                        "command_line": command_line or None,
                        "parent_image": _get_field(rec, "ParentImage", "ParentProcessName"),
                        "target_file": target_file,
                        "logon_type": _get_field(rec, "LogonType"),
                    },
                    raw_event=rec,
                    data_origin=data_origin,
                    is_synthetic=data_origin != "real",
                )
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Record {idx}: {exc}")

    return events, errors
