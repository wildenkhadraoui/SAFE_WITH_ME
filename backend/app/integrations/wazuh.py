"""Wazuh SIEM API client with authentication, health check, agent sync, and alert mapping."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.integrations.normalizer import (
    map_wazuh_level,
    parse_timestamp,
    safe_int,
    validate_ip,
)
from app.schemas.telemetry import DataOrigin, NormalizedEventInput, WazuhCheckResponse

logger = logging.getLogger(__name__)


def map_wazuh_alert_to_event(
    alert: dict[str, Any],
    *,
    data_origin: DataOrigin = "real",
) -> NormalizedEventInput:
    """Convert a Wazuh alert JSON document into the common normalized event schema."""
    rule = alert.get("rule") if isinstance(alert.get("rule"), dict) else {}
    agent = alert.get("agent") if isinstance(alert.get("agent"), dict) else {}
    data = alert.get("data") if isinstance(alert.get("data"), dict) else {}
    mitre = rule.get("mitre") if isinstance(rule.get("mitre"), dict) else {}

    severity, score = map_wazuh_level(rule.get("level"))
    groups = rule.get("groups") if isinstance(rule.get("groups"), list) else []
    group_set = {str(g).strip().lower() for g in groups if g is not None}
    if "sshd" in group_set and (group_set & {"authentication_failed", "authentication_failures"}):
        category = "ssh_auth_failure"
    elif (group_set & {"authentication_failed", "authentication_failures", "win_authentication_failed"}) and (
        "windows" in group_set or "win_authentication_failed" in group_set
    ):
        category = "authentication_failure"
    elif group_set & {"syscheck", "fim"}:
        category = "syscheck"
    elif "sudo" in group_set:
        category = "linux_sudo"
    else:
        category = str(groups[0]).lower() if groups else "wazuh_alert"

    timestamp = parse_timestamp(alert.get("timestamp") or alert.get("@timestamp"))
    description = str(rule.get("description") or alert.get("full_log") or "Wazuh security alert")

    return NormalizedEventInput(
        timestamp=timestamp,
        source_system="wazuh",
        hostname=agent.get("name") or alert.get("location"),
        source_ip=validate_ip(data.get("srcip") or data.get("src_ip")),
        destination_ip=validate_ip(data.get("dstip") or data.get("dest_ip")),
        source_port=safe_int(data.get("srcport") or data.get("src_port"), 0, 65535),
        destination_port=safe_int(data.get("dstport") or data.get("dest_port"), 0, 65535),
        protocol=str(data.get("protocol")).upper() if data.get("protocol") else None,
        username=data.get("srcuser") or data.get("dstuser") or data.get("username"),
        process_name=data.get("process") or alert.get("decoder", {}).get("name") if isinstance(alert.get("decoder"), dict) else None,
        event_category=category[:80],
        description=description,
        severity=severity,  # type: ignore[arg-type]
        severity_score=score,
        rule_id=str(rule.get("id")) if rule.get("id") is not None else None,
        mitre_info={
            "ids": mitre.get("id", []),
            "tactics": mitre.get("tactic", []),
            "techniques": mitre.get("technique", []),
            "source": "wazuh_rule",
        }
        if mitre
        else {},
        metadata={
            "wazuh_rule_level": rule.get("level"),
            "wazuh_rule_groups": groups,
            "wazuh_agent_id": agent.get("id"),
            "wazuh_agent_ip": agent.get("ip"),
            "location": alert.get("location"),
        },
        raw_event=alert,
        data_origin=data_origin,
        is_synthetic=data_origin != "real",
    )


class WazuhClient:
    """HTTP client for Wazuh Manager REST API."""

    def __init__(
        self,
        *,
        base_url: str,
        username: str,
        password: str,
        verify_ssl: bool = True,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self._transport = transport
        self._token: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> WazuhClient | None:
        cfg = settings or get_settings()
        if not cfg.wazuh_api_url.strip() or not cfg.wazuh_api_user.strip() or not cfg.wazuh_api_password:
            return None
        return cls(
            base_url=cfg.wazuh_api_url,
            username=cfg.wazuh_api_user,
            password=cfg.wazuh_api_password,
            verify_ssl=cfg.wazuh_verify_ssl,
            timeout=cfg.wazuh_timeout_seconds,
        )

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            verify=self.verify_ssl,
            timeout=self.timeout,
            transport=self._transport,
        )

    def authenticate(self) -> str:
        """Obtain JWT bearer token from Wazuh Manager API."""
        with self._client() as client:
            resp = client.post(
                "/security/user/authenticate",
                auth=(self.username, self.password),
            )
            resp.raise_for_status()
            payload = resp.json()
            token = payload.get("data", {}).get("token")
            if not token:
                raise RuntimeError("Wazuh authentication response did not include a token.")
            self._token = str(token)
            return self._token

    def _headers(self) -> dict[str, str]:
        if not self._token:
            self.authenticate()
        return {"Authorization": f"Bearer {self._token}"}

    def get_api_info(self) -> dict[str, Any]:
        with self._client() as client:
            resp = client.get("/", headers=self._headers())
            resp.raise_for_status()
            return dict(resp.json().get("data", {}))

    def list_agents(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._client() as client:
            resp = client.get(
                "/agents",
                params={"limit": limit},
                headers=self._headers(),
            )
            resp.raise_for_status()
            items = resp.json().get("data", {}).get("affected_items", [])
            return [item for item in items if isinstance(item, dict)]

    def check_health(self, enabled: bool = True) -> WazuhCheckResponse:
        if not enabled:
            return WazuhCheckResponse(
                configured=True,
                enabled=False,
                reachable=False,
                status="disabled",
                message="Wazuh credentials are set, but WAZUH_ENABLED is false.",
            )
        try:
            info = self.get_api_info()
            agents = self.list_agents(limit=500)
            return WazuhCheckResponse(
                configured=True,
                enabled=True,
                reachable=True,
                status="connected",
                message="Connected to Wazuh Manager API.",
                api_version=str(info.get("api_version")) if info.get("api_version") else None,
                agents_count=len(agents),
            )
        except httpx.HTTPError as exc:
            logger.warning("Wazuh health check failed: %s", exc.__class__.__name__)
            return WazuhCheckResponse(
                configured=True,
                enabled=True,
                reachable=False,
                status="error",
                message=f"Wazuh API request failed: {exc.__class__.__name__}",
            )
        except RuntimeError as exc:
            return WazuhCheckResponse(
                configured=True,
                enabled=True,
                reachable=False,
                status="error",
                message=str(exc),
            )
