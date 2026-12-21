"""Linux authentication (auth.log) and syslog parser."""

from __future__ import annotations

import re
from typing import Any

from app.integrations.normalizer import parse_timestamp, safe_int, validate_ip
from app.schemas.telemetry import DataOrigin, NormalizedEventInput

# Standard RFC 3164 syslog line: "Dec 20 12:01:02 host sshd[1234]: message"
SYSLOG_RE = re.compile(
    r"^(?P<ts>[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}T[\d:.+-]+Z?)\s+"
    r"(?P<host>\S+)\s+"
    r"(?P<proc>[\w\-./@]+?)(?:\[(?P<pid>\d+)\])?:\s+"
    r"(?P<msg>.*)$"
)

SSH_FAILED_RE = re.compile(
    r"Failed (?:password|publickey) for (?:invalid user )?(?P<user>\S+) from (?P<ip>\S+) port (?P<port>\d+)",
    re.IGNORECASE,
)
SSH_ACCEPTED_RE = re.compile(
    r"Accepted (?:password|publickey|keyboard-interactive/\S+) for (?P<user>\S+) from (?P<ip>\S+) port (?P<port>\d+)",
    re.IGNORECASE,
)
SSH_INVALID_USER_RE = re.compile(
    r"Invalid user (?P<user>\S+) from (?P<ip>\S+)(?: port (?P<port>\d+))?",
    re.IGNORECASE,
)
SUDO_RE = re.compile(r"^\s*(?P<user>\S+)\s*:.*COMMAND=(?P<cmd>.+)$")


def _parse_line(
    line: str,
    *,
    default_hostname: str | None,
    data_origin: DataOrigin,
) -> NormalizedEventInput:
    match = SYSLOG_RE.match(line.strip())
    if not match:
        raise ValueError("Line does not match expected syslog/auth.log format.")

    ts = parse_timestamp(match.group("ts"))
    hostname = match.group("host") or default_hostname
    proc = match.group("proc")
    pid = safe_int(match.group("pid"), 0)
    msg = match.group("msg").strip()

    category = "linux_syslog"
    severity = "info"
    score = 10
    username: str | None = None
    source_ip: str | None = None
    source_port: int | None = None
    rule_id: str | None = None

    if m := SSH_FAILED_RE.search(msg):
        category = "ssh_auth_failure"
        severity = "medium"
        score = 55
        username = m.group("user")
        source_ip = validate_ip(m.group("ip"))
        source_port = safe_int(m.group("port"), 0, 65535)
        rule_id = "LINUX-SSH-FAIL"
    elif m := SSH_ACCEPTED_RE.search(msg):
        category = "ssh_auth_success"
        severity = "info"
        score = 20
        username = m.group("user")
        source_ip = validate_ip(m.group("ip"))
        source_port = safe_int(m.group("port"), 0, 65535)
        rule_id = "LINUX-SSH-ACCEPT"
    elif m := SSH_INVALID_USER_RE.search(msg):
        category = "ssh_invalid_user"
        severity = "medium"
        score = 50
        username = m.group("user")
        source_ip = validate_ip(m.group("ip"))
        source_port = safe_int(m.group("port"), 0, 65535)
        rule_id = "LINUX-SSH-INVALID"
    elif "sudo" in proc.lower() and (m := SUDO_RE.search(msg)):
        category = "linux_sudo"
        severity = "low"
        score = 30
        username = m.group("user")
        rule_id = "LINUX-SUDO"
    elif "authentication failure" in msg.lower():
        category = "auth_failure"
        severity = "medium"
        score = 50
        rule_id = "LINUX-PAM-FAIL"

    return NormalizedEventInput(
        timestamp=ts,
        source_system="linux_auth" if ("ssh" in proc.lower() or "sudo" in proc.lower() or "pam" in msg.lower()) else "linux_syslog",
        hostname=hostname,
        source_ip=source_ip,
        source_port=source_port,
        destination_port=22 if "ssh" in proc.lower() else None,
        protocol="TCP" if "ssh" in proc.lower() else None,
        username=username,
        process_name=proc,
        process_id=pid,
        event_category=category,
        description=f"{proc}: {msg}",
        severity=severity,  # type: ignore[arg-type]
        severity_score=score,
        rule_id=rule_id,
        metadata={"raw_message": msg},
        raw_event={"line": line.strip()},
        data_origin=data_origin,
        is_synthetic=data_origin != "real",
    )


def parse_linux_logs(
    payload: list[dict[str, Any]] | dict[str, Any] | str,
    *,
    default_hostname: str | None = None,
    data_origin: DataOrigin = "real",
) -> tuple[list[NormalizedEventInput], list[str]]:
    """Parse Linux auth.log/syslog text lines or structured JSON records."""
    events: list[NormalizedEventInput] = []
    errors: list[str] = []

    if isinstance(payload, str):
        for idx, line in enumerate(payload.splitlines()):
            if not line.strip():
                continue
            try:
                events.append(
                    _parse_line(line, default_hostname=default_hostname, data_origin=data_origin)
                )
            except ValueError as exc:
                errors.append(f"Line {idx}: {exc}")
        return events, errors

    records = [payload] if isinstance(payload, dict) else payload
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            errors.append(f"Record {idx}: expected object")
            continue
        try:
            if isinstance(rec.get("line"), str):
                ev = _parse_line(
                    rec["line"],
                    default_hostname=rec.get("hostname") or default_hostname,
                    data_origin=data_origin,
                )
                ev.raw_event = rec
                events.append(ev)
            else:
                ts = parse_timestamp(rec.get("timestamp"))
                msg = str(rec.get("message") or rec.get("description") or "Linux system event")
                proc = str(rec.get("process") or rec.get("program") or "syslog")
                host = rec.get("hostname") or default_hostname
                synthetic_line = f"{ts.isoformat()} {host or 'unknown'} {proc}: {msg}"
                ev = _parse_line(
                    synthetic_line,
                    default_hostname=default_hostname,
                    data_origin=data_origin,
                )
                ev.raw_event = rec
                events.append(ev)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Record {idx}: {exc}")

    return events, errors
