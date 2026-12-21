"""Verified MITRE ATT&CK Enterprise reference catalog for supported detection rules."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.detection import MitreTechnique

# Strictly verified real MITRE ATT&CK Enterprise technique IDs matching our implemented rules.
VERIFIED_MITRE_TECHNIQUES: list[dict[str, str]] = [
    {
        "technique_id": "T1110",
        "name": "Brute Force",
        "tactic": "Credential Access",
        "description": (
            "Adversaries may use brute force techniques to gain access to accounts when "
            "passwords are unknown or when password hashes are obtained."
        ),
        "url": "https://attack.mitre.org/techniques/T1110/",
    },
    {
        "technique_id": "T1110.001",
        "name": "Brute Force: Password Guessing",
        "tactic": "Credential Access",
        "description": (
            "Adversaries with no prior knowledge of legitimate credentials may guess passwords "
            "to attempt access to accounts (e.g., repeated SSH or Windows failed logons)."
        ),
        "url": "https://attack.mitre.org/techniques/T1110/001/",
    },
    {
        "technique_id": "T1046",
        "name": "Network Service Discovery",
        "tactic": "Discovery",
        "description": (
            "Adversaries may attempt to get a listing of services running on remote hosts and "
            "local network infrastructure devices via port scanning or IDS-detected probes."
        ),
        "url": "https://attack.mitre.org/techniques/T1046/",
    },
    {
        "technique_id": "T1059.001",
        "name": "Command and Scripting Interpreter: PowerShell",
        "tactic": "Execution",
        "description": (
            "Adversaries may abuse PowerShell commands and scripts for execution, including "
            "encoded commands, hidden windows, or download cradles."
        ),
        "url": "https://attack.mitre.org/techniques/T1059/001/",
    },
    {
        "technique_id": "T1071",
        "name": "Application Layer Protocol",
        "tactic": "Command and Control",
        "description": (
            "Adversaries may communicate using OSI application layer protocols to avoid "
            "detection and network filtering, blending command and control traffic."
        ),
        "url": "https://attack.mitre.org/techniques/T1071/",
    },
    {
        "technique_id": "T1565.001",
        "name": "Data Manipulation: Stored Data Manipulation",
        "tactic": "Impact",
        "description": (
            "Adversaries may insert, delete, or manipulate data at rest on monitored systems "
            "to influence external outcomes or hide activity."
        ),
        "url": "https://attack.mitre.org/techniques/T1565/001/",
    },
    {
        "technique_id": "T1548.003",
        "name": "Abuse Elevation Control Mechanism: Sudo and Sudo Caching",
        "tactic": "Privilege Escalation",
        "description": (
            "Adversaries may perform sudo caching and/or use the sudoers file to elevate "
            "privileges on Linux/macOS systems."
        ),
        "url": "https://attack.mitre.org/techniques/T1548/003/",
    },
    {
        "technique_id": "T1078",
        "name": "Valid Accounts",
        "tactic": "Defense Evasion / Initial Access",
        "description": (
            "Adversaries may obtain and abuse credentials of existing accounts as a means of "
            "gaining initial access, persistence, privilege escalation, or defense evasion."
        ),
        "url": "https://attack.mitre.org/techniques/T1078/",
    },
]

TECHNIQUE_MAP: dict[str, dict[str, str]] = {t["technique_id"]: t for t in VERIFIED_MITRE_TECHNIQUES}


def seed_mitre_techniques(db: Session) -> int:
    """Idempotently seed verified MITRE ATT&CK techniques into the database."""
    inserted = 0
    for item in VERIFIED_MITRE_TECHNIQUES:
        existing = db.scalar(
            select(MitreTechnique).where(MitreTechnique.technique_id == item["technique_id"])
        )
        if existing is None:
            db.add(MitreTechnique(**item))
            inserted += 1
    if inserted:
        db.commit()
    return inserted


def resolve_mitre_mappings(
    technique_ids: list[str],
    *,
    evidence_note: str,
    mapping_source: str = "rule_confirmed",
) -> list[dict[str, str]]:
    """Resolve only verified MITRE technique IDs and attach explicit evidence."""
    mappings: list[dict[str, str]] = []
    for tid in technique_ids:
        tech = TECHNIQUE_MAP.get(tid.strip().upper())
        if not tech:
            continue
        mappings.append(
            {
                "technique_id": tech["technique_id"],
                "name": tech["name"],
                "tactic": tech["tactic"],
                "url": tech["url"],
                "evidence": evidence_note,
                "mapping_source": mapping_source,
            }
        )
    return mappings
