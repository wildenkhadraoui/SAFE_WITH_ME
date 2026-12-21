"""Shared normalization, timestamp parsing, severity mapping, and deduplication."""

from __future__ import annotations

import hashlib
import ipaddress
import json
from datetime import UTC, datetime
from typing import Any

SEVERITY_SCORE_MAP: dict[str, int] = {
    "info": 10,
    "low": 25,
    "medium": 50,
    "high": 75,
    "critical": 95,
}


def parse_timestamp(value: Any) -> datetime:
    """Parse common ISO-8601, epoch, or syslog timestamps into UTC-aware datetime."""
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)

    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=UTC)

    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = f"{text[:-1]}+00:00"
        # Handle compact offsets like +0000 used by Wazuh/Suricata.
        if len(text) >= 5 and text[-5] in {"+", "-"} and text[-4:].isdigit():
            text = f"{text[:-2]}:{text[-2:]}"
        try:
            dt = datetime.fromisoformat(text)
            return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            pass

        # Common syslog format: "Dec 20 12:15:01"
        for fmt in ("%b %d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(text, fmt)
                if fmt == "%b %d %H:%M:%S":
                    parsed = parsed.replace(year=datetime.now(UTC).year)
                return parsed.replace(tzinfo=UTC)
            except ValueError:
                continue

    raise ValueError(f"Unparseable timestamp: {value!r}")


def validate_ip(value: Any) -> str | None:
    """Return canonical IP string if valid, otherwise None."""
    if not value or not isinstance(value, str):
        return None
    candidate = value.strip()
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def safe_int(value: Any, min_val: int | None = None, max_val: int | None = None) -> int | None:
    """Convert value to int safely within optional bounds."""
    if value is None or value == "":
        return None
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None
    if min_val is not None and num < min_val:
        return None
    if max_val is not None and num > max_val:
        return None
    return num


def map_suricata_severity(level: Any) -> tuple[str, int]:
    """Suricata severity 1 = highest, 2 = medium/high, 3+ = low/info."""
    num = safe_int(level)
    if num == 1:
        return "high", 75
    if num == 2:
        return "medium", 50
    if num == 3:
        return "low", 25
    return "info", 10


def map_wazuh_level(level: Any) -> tuple[str, int]:
    """Map Wazuh rule level (0..15) to normalized severity and 0..100 score."""
    num = safe_int(level, 0, 20)
    if num is None:
        return "info", 10
    score = min(100, round((num / 15) * 100))
    if num >= 13:
        return "critical", max(score, 90)
    if num >= 10:
        return "high", max(score, 70)
    if num >= 7:
        return "medium", max(score, 50)
    if num >= 4:
        return "low", max(score, 25)
    return "info", max(score, 10)


def map_severity_label(value: str | None) -> tuple[str, int]:
    """Normalize arbitrary severity labels."""
    if not value:
        return "info", SEVERITY_SCORE_MAP["info"]
    label = value.strip().lower()
    if label in SEVERITY_SCORE_MAP:
        return label, SEVERITY_SCORE_MAP[label]
    if label in {"warn", "warning"}:
        return "medium", SEVERITY_SCORE_MAP["medium"]
    if label in {"err", "error"}:
        return "high", SEVERITY_SCORE_MAP["high"]
    if label in {"emerg", "emergency", "alert", "crit"}:
        return "critical", SEVERITY_SCORE_MAP["critical"]
    if label in {"notice", "informational"}:
        return "info", SEVERITY_SCORE_MAP["info"]
    return "info", SEVERITY_SCORE_MAP["info"]


def compute_event_hash(
    *,
    timestamp: datetime,
    source_system: str,
    hostname: str | None,
    source_ip: str | None,
    destination_ip: str | None,
    rule_id: str | None,
    event_category: str,
    description: str,
    data_origin: str,
    raw_event: dict[str, Any],
) -> str:
    """Compute a deterministic SHA-256 fingerprint for deduplication."""
    raw_canonical = json.dumps(raw_event, sort_keys=True, separators=(",", ":"), default=str)
    payload = {
        "timestamp": timestamp.astimezone(UTC).isoformat(),
        "source_system": source_system.strip().lower(),
        "hostname": (hostname or "").strip().lower(),
        "source_ip": source_ip or "",
        "destination_ip": destination_ip or "",
        "rule_id": (rule_id or "").strip(),
        "event_category": event_category.strip().lower(),
        "description": description.strip(),
        "data_origin": data_origin,
        "raw_sha256": hashlib.sha256(raw_canonical.encode("utf-8")).hexdigest(),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
