"""Search Hugging Face Hub for trustworthy host-log & IDS datasets.

Targets actual Windows Security Event Logs, Sysmon, Linux auth/SSH brute-force,
and Suricata alert logs (not just numeric ML flow tables).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]

QUERIES = [
    "sysmon",
    "windows event log security",
    "evtx",
    "auth.log ssh",
    "ssh brute force log",
    "loghub",
    "suricata eve",
    "splunk attack data",
    "wazuh",
    "security-log-samples",
]


def main() -> None:
    api = HfApi()
    seen: dict[str, dict[str, Any]] = {}

    for query in QUERIES:
        try:
            items = list(api.list_datasets(search=query, sort="downloads", limit=8))
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] query={query!r} failed: {exc}")
            continue
        for ds in items:
            rid = ds.id
            if rid in seen:
                if query not in seen[rid]["matched_queries"]:
                    seen[rid]["matched_queries"].append(query)
                continue
            card = getattr(ds, "card_data", None) or {}
            if not isinstance(card, dict):
                card = card.to_dict() if hasattr(card, "to_dict") else {}
            seen[rid] = {
                "repo_id": rid,
                "author": getattr(ds, "author", None),
                "downloads": getattr(ds, "downloads", 0) or 0,
                "likes": getattr(ds, "likes", 0) or 0,
                "gated": bool(getattr(ds, "gated", False)),
                "last_modified": str(getattr(ds, "last_modified", ""))[:10],
                "license": card.get("license"),
                "matched_queries": [query],
            }

    ranked = sorted(seen.values(), key=lambda x: (x["downloads"], x["likes"]), reverse=True)
    out_path = ROOT / "docs" / "hf_host_log_discovery.json"
    out_path.write_text(json.dumps(ranked, indent=2), encoding="utf-8")
    print(f"Discovered {len(ranked)} unique candidate repos -> {out_path}")
    for row in ranked[:25]:
        print(
            f"  {row['repo_id']} | dl={row['downloads']} likes={row['likes']} "
            f"lic={row['license']} gated={row['gated']} q={row['matched_queries']}"
        )


if __name__ == "__main__":
    main()
