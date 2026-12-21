#!/usr/bin/env python3
r"""
SAFE_WITH_ME — Explicit loader for synthetic Phase 2 demonstration events.

Every loaded record is explicitly stamped with data_origin="synthetic" and
is_synthetic=True so synthetic demos are never confused with real telemetry.

Usage:
    backend\.venv\Scripts\python.exe scripts/load_synthetic_samples.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Load clearly labeled synthetic events.")
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8000/api/v1",
        help="SAFE_WITH_ME backend API v1 base URL.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=Path("attack-scenarios/synthetic_phase2_samples.json"),
        help="Path to synthetic JSON sample file.",
    )
    args = parser.parse_args()

    data = json.loads(args.file.read_text(encoding="utf-8"))
    endpoints = [
        ("suricata", "/events/ingest/suricata", data.get("suricata", [])),
        ("windows", "/events/ingest/windows", data.get("windows", [])),
        ("linux", "/events/ingest/linux", "\n".join(data.get("linux_lines", []))),
        ("wazuh", "/events/ingest/wazuh", data.get("wazuh", [])),
    ]

    with httpx.Client(base_url=args.api_url.rstrip("/"), timeout=15.0) as client:
        for label, path, payload in endpoints:
            if not payload:
                continue
            resp = client.post(
                path,
                json={"payload": payload, "data_origin": "synthetic"},
            )
            resp.raise_for_status()
            res = resp.json()
            print(
                f"[{label}] received={res['received']} ingested={res['ingested']} "
                f"duplicates={res['duplicates_skipped']} rejected={res['rejected']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
