"""Threat intelligence foundations: local IOC store, normalization, lookup, and optional providers."""

from __future__ import annotations

import ipaddress
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.detection import ThreatIndicator

MD5_RE = re.compile(r"^[a-fA-F0-9]{32}$")
SHA1_RE = re.compile(r"^[a-fA-F0-9]{40}$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")


def normalize_indicator_value(indicator_type: str, value: str) -> str:
    """Validate and normalize an IOC value according to its declared type."""
    itype = indicator_type.strip().lower()
    raw = value.strip()
    if not raw:
        raise ValueError("Indicator value cannot be empty.")

    if itype == "ip":
        return str(ipaddress.ip_address(raw))
    if itype == "hash":
        lowered = raw.lower()
        if not (MD5_RE.match(lowered) or SHA1_RE.match(lowered) or SHA256_RE.match(lowered)):
            raise ValueError("File hash must be a valid MD5 (32), SHA-1 (40), or SHA-256 (64) hex digest.")
        return lowered
    if itype == "domain":
        lowered = raw.lower().rstrip(".")
        if not DOMAIN_RE.match(lowered):
            raise ValueError(f"Invalid domain indicator: {raw!r}")
        return lowered
    if itype == "url":
        parsed = urlparse(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"Invalid URL indicator (http/https required): {raw!r}")
        return raw
    raise ValueError(f"Unsupported indicator type: {indicator_type!r} (expected ip, domain, url, or hash).")


def lookup_indicators_in_db(
    db: Session,
    values: list[str],
) -> list[ThreatIndicator]:
    """Lookup any matching IOCs across IP, domain, URL, or file hash values."""
    normalized: set[str] = set()
    for v in values:
        if not v:
            continue
        cleaned = v.strip().lower()
        if cleaned:
            normalized.add(cleaned)
    if not normalized:
        return []
    return list(
        db.scalars(select(ThreatIndicator).where(ThreatIndicator.value.in_(normalized))).all()
    )


def extract_candidate_indicators_from_event(
    *,
    source_ip: str | None = None,
    destination_ip: str | None = None,
    metadata: dict[str, Any] | None = None,
    description: str = "",
) -> list[str]:
    """Extract candidate IP/domain/hash/URL strings from a normalized event."""
    candidates: list[str] = []
    if source_ip:
        candidates.append(source_ip)
    if destination_ip:
        candidates.append(destination_ip)
    if isinstance(metadata, dict):
        for key in ("domain", "rrname", "hostname", "url", "sha256", "md5", "sha1", "hash"):
            val = metadata.get(key)
            if isinstance(val, str) and val.strip():
                candidates.append(val.strip())
    # Look for embedded SHA-256 digests inside description text if present.
    for match in re.findall(r"\b[a-fA-F0-9]{64}\b", description):
        candidates.append(match.lower())
    return list(dict.fromkeys(candidates))


def get_provider_statuses(settings: Settings | None = None) -> list[dict[str, Any]]:
    """Return honest configuration status of optional external threat intelligence APIs."""
    cfg = settings or get_settings()
    return [
        {
            "provider": "local_ioc_db",
            "name": "Local IOC Database",
            "configured": True,
            "optional": False,
            "status": "active",
            "notes": "Offline PostgreSQL-backed indicator matching (IP, domain, URL, hash).",
        },
        {
            "provider": "virustotal",
            "name": "VirusTotal API",
            "configured": cfg.virustotal_configured,
            "optional": True,
            "status": "configured_standby" if cfg.virustotal_configured else "not_configured",
            "notes": "Optional server-side enrichment. Requires VIRUSTOTAL_API_KEY in .env.",
        },
        {
            "provider": "abuseipdb",
            "name": "AbuseIPDB API",
            "configured": cfg.abuseipdb_configured,
            "optional": True,
            "status": "configured_standby" if cfg.abuseipdb_configured else "not_configured",
            "notes": "Optional server-side IP reputation enrichment. Requires ABUSEIPDB_API_KEY in .env.",
        },
        {
            "provider": "alienvault_otx",
            "name": "AlienVault OTX API",
            "configured": cfg.otx_configured,
            "optional": True,
            "status": "configured_standby" if cfg.otx_configured else "not_configured",
            "notes": "Optional server-side pulse enrichment. Requires OTX_API_KEY in .env.",
        },
    ]


def build_external_enrichment_status(indicator: ThreatIndicator) -> dict[str, Any]:
    """
    Prepare optional external enrichment metadata without fabricating scores.
    If API keys are absent, returns explicit 'not_configured' statuses.
    """
    cfg = get_settings()
    results: dict[str, Any] = {
        "checked_at_utc": datetime.now(UTC).isoformat(),
        "providers": {},
    }
    for key, configured in (
        ("virustotal", cfg.virustotal_configured),
        ("abuseipdb", cfg.abuseipdb_configured),
        ("alienvault_otx", cfg.otx_configured),
    ):
        cached = indicator.enrichment_cache.get(key) if isinstance(indicator.enrichment_cache, dict) else None
        if cached:
            results["providers"][key] = cached
        elif not configured:
            results["providers"][key] = {
                "status": "not_configured",
                "message": "Server-side API key is not configured. No lookup performed.",
            }
        else:
            results["providers"][key] = {
                "status": "ready",
                "message": "API key configured; live external query requires explicit outbound enrichment trigger.",
            }
    return results
