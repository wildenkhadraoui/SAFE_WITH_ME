"""Normalized defensive cybersecurity label taxonomy and CSV export safety helpers."""

from __future__ import annotations

from typing import Any

NORMALIZED_LABELS = frozenset({"benign", "suspicious", "malicious", "unknown"})

# Exact & lowercased mappings from established public benchmarks into SAFE_WITH_ME taxonomy.
# Original labels are ALWAYS preserved alongside normalized labels.
KNOWN_LABEL_MAP: dict[str, str] = {
    # Benign / normal traffic
    "0": "benign",
    "normal": "benign",
    "benign": "benign",
    "clean": "benign",
    "legitimate": "benign",
    "background": "benign",
    # Suspicious / reconnaissance / probing
    "analysis": "suspicious",
    "reconnaissance": "suspicious",
    "recon": "suspicious",
    "portscan": "suspicious",
    "port_scan": "suspicious",
    "scan": "suspicious",
    "fuzzers": "suspicious",
    "suspicious": "suspicious",
    "anomaly": "suspicious",
    # Malicious / confirmed attack categories (UNSW-NB15, CICIDS2017/2018, BoT-IoT)
    "1": "malicious",
    "malicious": "malicious",
    "attack": "malicious",
    "dos": "malicious",
    "ddos": "malicious",
    "exploits": "malicious",
    "exploit": "malicious",
    "backdoor": "malicious",
    "backdoors": "malicious",
    "shellcode": "malicious",
    "worms": "malicious",
    "generic": "malicious",
    "brute force": "malicious",
    "bruteforce": "malicious",
    "ftp-patator": "malicious",
    "ssh-patator": "malicious",
    "bot": "malicious",
    "botnet": "malicious",
    "infiltration": "malicious",
    "heartbleed": "malicious",
    "theft": "malicious",
    "keylogging": "malicious",
    "data_exfiltration": "malicious",
}

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def map_original_label(
    raw_label: Any,
    *,
    binary_label: Any = None,
    custom_map: dict[str, str] | None = None,
) -> tuple[str | None, str]:
    """
    Map an original dataset label into {benign, suspicious, malicious, unknown}.
    Never fabricates a ground-truth label when missing or unrecognized.
    """
    original = str(raw_label).strip() if raw_label is not None and str(raw_label).strip() else None
    if original is not None:
        key = original.lower()
        if custom_map and key in {k.lower(): v for k, v in custom_map.items()}:
            lowered_custom = {k.lower(): v.lower() for k, v in custom_map.items()}
            mapped = lowered_custom[key]
            if mapped in NORMALIZED_LABELS:
                return original, mapped

        if key in KNOWN_LABEL_MAP:
            return original, KNOWN_LABEL_MAP[key]

        # Substring fallback only for clearly named attack families.
        if any(tok in key for tok in ("ddos", "dos ", "brute", "sql injection", "xss", "exploit", "malware", "trojan", "ransom")):
            return original, "malicious"
        if any(tok in key for tok in ("scan", "recon", "probe", "fuzzer")):
            return original, "suspicious"
        if key.startswith("benign") or key.startswith("normal"):
            return original, "benign"

    if binary_label is not None and str(binary_label).strip() != "":
        bkey = str(binary_label).strip().lower()
        if bkey in {"0", "false", "benign", "normal"}:
            return original or str(binary_label).strip(), "benign"
        if bkey in {"1", "true", "malicious", "attack"}:
            return original or str(binary_label).strip(), "malicious"

    return original, "unknown"


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection (CWE-1236) in exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text
