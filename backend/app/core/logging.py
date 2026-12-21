"""Structured logging, request correlation IDs, and sensitive-data redaction."""

from __future__ import annotations

import json
import logging
import re
import sys
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

_VALID_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# Redact credentials, bearer tokens, API keys, and passwords from any formatted log line.
_REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"), r"\1[REDACTED]"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret_key|secret|api_key|access_token|refresh_token|"
            r"authorization|x-ai-api-key|wazuh_api_password|virustotal_api_key|"
            r"abuseipdb_api_key|otx_api_key)\b(\s*[:=]\s*)(['\"]?)[^\s,'\";}]{4,}\3"
        ),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"(postgresql(?:\+\w+)?://[^:\s/]+:)([^@\s]+)(@)"), r"\1[REDACTED]\3"),
)


def sanitize_request_id(raw: str | None) -> str:
    """Validate client-supplied X-Request-ID or generate a safe UUID4."""
    if raw and _VALID_REQUEST_ID_RE.match(raw.strip()):
        return raw.strip()
    return uuid.uuid4().hex


def redact_sensitive_text(message: str) -> str:
    """Scrub secret values, tokens, and credentials from log strings."""
    cleaned = message
    for pattern, replacement in _REDACT_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


class RequestContextFilter(logging.Filter):
    """Attach the active correlation request_id to every LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        return True


class SensitiveDataFilter(logging.Filter):
    """Redact credentials, tokens, and passwords before logs reach any sink."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            redacted = redact_sensitive_text(rendered)
            if redacted != rendered:
                record.msg = redacted
                record.args = ()
        except Exception:
            record.msg = "[LOG_FORMAT_ERROR]"
            record.args = ()
        return True


class JsonLogFormatter(logging.Formatter):
    """Single-line JSON formatter with ISO-8601 UTC timestamps and correlation ID."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": redact_sensitive_text(record.getMessage()),
        }
        for attr in ("method", "path", "status_code", "duration_ms"):
            if hasattr(record, attr):
                payload[attr] = getattr(record, attr)
        if record.exc_info:
            payload["exception_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(payload, default=str)


def configure_logging(debug: bool = False, log_format: str = "text") -> None:
    """Configure consistent, redacted structured logging."""
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    if log_format == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)-8s | req=%(request_id)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
    handler.addFilter(RequestContextFilter())
    handler.addFilter(SensitiveDataFilter())

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)
