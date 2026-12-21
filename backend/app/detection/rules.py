"""Default configurable detection rule definitions for SAFE_WITH_ME."""

from __future__ import annotations

from typing import Any

# Every rule explicitly declares required event fields, trigger conditions,
# verified MITRE ATT&CK technique IDs, and false-positive considerations.
DEFAULT_DETECTION_RULES: list[dict[str, Any]] = [
    {
        "rule_key": "RULE-SSH-BRUTE-FORCE",
        "name": "SSH Brute-Force Attempts",
        "description": (
            "Detects repeated SSH authentication failures from the same source IP "
            "targeting a host within a configurable time window, noting any subsequent success."
        ),
        "enabled": True,
        "severity": "high",
        "category": "credential_access",
        "required_fields": ["event_category", "source_ip", "hostname", "timestamp"],
        "conditions": {
            "rule_type": "threshold",
            "event_categories": ["ssh_auth_failure", "ssh_invalid_user"],
            "group_by": ["source_ip", "hostname"],
            "threshold": 2,
            "window_minutes": 15,
            "check_success_followup": True,
        },
        "mitre_technique_ids": ["T1110", "T1110.001"],
        "false_positive_notes": (
            "Legitimate automated deployments, stale SSH keys, or misconfigured monitoring "
            "scripts can generate bursts of failed SSH logins."
        ),
        "confidence": 0.85,
    },
    {
        "rule_key": "RULE-NETWORK-SCAN",
        "name": "Network Scanning & Reconnaissance",
        "description": (
            "Detects Suricata IDS scan signatures or high-frequency probing from a single source IP."
        ),
        "enabled": True,
        "severity": "medium",
        "category": "discovery",
        "required_fields": ["source_system", "description", "source_ip", "timestamp"],
        "conditions": {
            "rule_type": "keyword_match",
            "source_systems": ["suricata"],
            "keywords": ["scan", "recon", "nmap", "probe", "attempted information leak"],
            "event_categories": ["ids_attempted_information_leak", "ids_alert"],
            "group_by": ["source_ip"],
        },
        "mitre_technique_ids": ["T1046"],
        "false_positive_notes": (
            "Authorized vulnerability scanners, IT asset inventory tools, and internal health "
            "checks routinely trigger network scan signatures."
        ),
        "confidence": 0.78,
    },
    {
        "rule_key": "RULE-SUSPICIOUS-POWERSHELL",
        "name": "Suspicious PowerShell Execution",
        "description": (
            "Detects PowerShell/pwsh execution containing encoded commands, hidden windows, "
            "download cradles, or execution policy bypass flags."
        ),
        "enabled": True,
        "severity": "high",
        "category": "execution",
        "required_fields": ["event_category", "hostname", "description", "timestamp"],
        "conditions": {
            "rule_type": "keyword_match",
            "event_categories": ["suspicious_powershell"],
            "keywords": [
                "-encodedcommand",
                "-enc ",
                "frombase64string",
                "invoke-expression",
                "downloadstring",
                "-windowstyle hidden",
                "bypass",
            ],
            "group_by": ["hostname", "username"],
        },
        "mitre_technique_ids": ["T1059.001"],
        "false_positive_notes": (
            "Some legitimate software installers, endpoint management tools, and admin scripts "
            "use encoded or hidden PowerShell commands."
        ),
        "confidence": 0.88,
    },
    {
        "rule_key": "RULE-FILE-INTEGRITY",
        "name": "File Integrity Modification",
        "description": (
            "Detects unexpected file creation or modification events reported by Sysmon or Wazuh FIM."
        ),
        "enabled": True,
        "severity": "medium",
        "category": "impact",
        "required_fields": ["event_category", "hostname", "timestamp"],
        "conditions": {
            "rule_type": "keyword_match",
            "event_categories": ["file_modification", "syscheck", "fim"],
            "keywords": [],
            "group_by": ["hostname"],
        },
        "mitre_technique_ids": ["T1565.001"],
        "false_positive_notes": (
            "OS patching, package updates, and application upgrades frequently modify monitored "
            "files and directories."
        ),
        "confidence": 0.70,
    },
    {
        "rule_key": "RULE-SUSPICIOUS-NETWORK",
        "name": "Suspicious Network Communication / C2 Indicators",
        "description": (
            "Detects IDS trojan/C2 beacon alerts or any event whose IP, domain, URL, or hash "
            "matches an active indicator in the local Threat Intelligence database."
        ),
        "enabled": True,
        "severity": "critical",
        "category": "command_and_control",
        "required_fields": ["description", "timestamp"],
        "conditions": {
            "rule_type": "network_or_ti",
            "keywords": ["c2", "beacon", "trojan", "malware", "botnet", "command and control"],
            "match_local_ti": True,
            "group_by": ["source_ip", "destination_ip"],
        },
        "mitre_technique_ids": ["T1071"],
        "false_positive_notes": (
            "CDN traffic, security vendor telemetry, or outdated threat-intel feeds may cause "
            "false positives; always verify indicator freshness and source context."
        ),
        "confidence": 0.82,
    },
    {
        "rule_key": "RULE-WINDOWS-FAILED-LOGON",
        "name": "Windows Failed Logon Activity",
        "description": (
            "Detects Windows Security EventID 4625 failed logon attempts targeting accounts."
        ),
        "enabled": True,
        "severity": "medium",
        "category": "credential_access",
        "required_fields": ["event_category", "hostname", "timestamp"],
        "conditions": {
            "rule_type": "threshold",
            "event_categories": ["authentication_failure"],
            "group_by": ["source_ip", "hostname"],
            "threshold": 1,
            "window_minutes": 15,
        },
        "mitre_technique_ids": ["T1110.001", "T1078"],
        "false_positive_notes": (
            "Cached expired passwords on domain-joined services or mobile devices commonly "
            "generate EventID 4625 records."
        ),
        "confidence": 0.72,
    },
    {
        "rule_key": "RULE-PRIVILEGE-SUDO",
        "name": "Linux Privilege Elevation via Sudo",
        "description": (
            "Records sudo command invocations for visibility into privileged administrative or "
            "unauthorized privilege-escalation activity."
        ),
        "enabled": True,
        "severity": "low",
        "category": "privilege_escalation",
        "required_fields": ["event_category", "hostname", "timestamp"],
        "conditions": {
            "rule_type": "keyword_match",
            "event_categories": ["linux_sudo"],
            "keywords": [],
            "group_by": ["hostname", "username"],
        },
        "mitre_technique_ids": ["T1548.003"],
        "false_positive_notes": (
            "Routine sysadmin maintenance relies heavily on sudo; review command arguments and "
            "user context before escalating."
        ),
        "confidence": 0.65,
    },
]
