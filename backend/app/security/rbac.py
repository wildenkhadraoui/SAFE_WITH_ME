"""Explicit Role-Based Access Control (RBAC) permission matrix for SAFE_WITH_ME."""

from __future__ import annotations

VALID_ROLES = frozenset({"admin", "soc_analyst", "security_engineer", "viewer"})

ROLE_LABELS: dict[str, str] = {
    "admin": "Administrator",
    "soc_analyst": "SOC Analyst",
    "security_engineer": "Security Engineer",
    "viewer": "Viewer",
}

# Explicit permissions covering every required platform domain.
ALL_PERMISSIONS = frozenset(
    {
        "users:manage",
        "audit:read",
        "system:read",
        "system:configure",
        "agents:read",
        "agents:manage",
        "events:read",
        "events:ingest",
        "rules:read",
        "rules:manage",
        "alerts:read",
        "alerts:investigate",
        "incidents:read",
        "incidents:manage",
        "threat_intel:read",
        "threat_intel:manage",
        "datasets:read",
        "datasets:manage",
        "ai:read",
        "ai:use",
        "knowledge_base:read",
        "knowledge_base:manage",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": ALL_PERMISSIONS,
    "security_engineer": frozenset(
        {
            "system:read",
            "agents:read",
            "agents:manage",
            "events:read",
            "events:ingest",
            "rules:read",
            "rules:manage",
            "alerts:read",
            "alerts:investigate",
            "incidents:read",
            "incidents:manage",
            "threat_intel:read",
            "threat_intel:manage",
            "datasets:read",
            "datasets:manage",
            "ai:read",
            "ai:use",
            "knowledge_base:read",
            "knowledge_base:manage",
        }
    ),
    "soc_analyst": frozenset(
        {
            "system:read",
            "agents:read",
            "events:read",
            "rules:read",
            "alerts:read",
            "alerts:investigate",
            "incidents:read",
            "incidents:manage",
            "threat_intel:read",
            "threat_intel:manage",
            "datasets:read",
            "ai:read",
            "ai:use",
            "knowledge_base:read",
        }
    ),
    "viewer": frozenset(
        {
            "system:read",
            "agents:read",
            "events:read",
            "rules:read",
            "alerts:read",
            "incidents:read",
            "threat_intel:read",
            "datasets:read",
            "ai:read",
            "knowledge_base:read",
        }
    ),
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def permissions_for_role(role: str) -> list[str]:
    return sorted(ROLE_PERMISSIONS.get(role, frozenset()))
