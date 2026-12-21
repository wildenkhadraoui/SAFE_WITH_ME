#!/usr/bin/env python3
"""
SAFE_WITH_ME — Live Hugging Face Cybersecurity Dataset Discovery Script.

Queries the official Hugging Face Hub API for public defensive cybersecurity
datasets, capturing exact repository IDs, commit revisions (SHA), licenses
(from card metadata when declared), downloads, likes, and sample files.
"""

from __future__ import annotations

import json
from pathlib import Path

from huggingface_hub import HfApi


def main() -> int:
    api = HfApi()
    queries = [
        "CICIDS2017",
        "CSE-CIC-IDS2018",
        "UNSW-NB15",
        "Bot-IoT",
        "windows security log",
        "linux auth log",
        "cybersecurity intrusion",
    ]
    results: dict[str, list[dict]] = {}

    for query in queries:
        found = list(api.list_datasets(search=query, sort="downloads", limit=5))
        entries = []
        for ds in found:
            info = api.dataset_info(ds.id)
            card = info.card_data.to_dict() if info.card_data else {}
            files = [s.rfilename for s in (info.siblings or [])][:8]
            entries.append(
                {
                    "id": info.id,
                    "author": info.author,
                    "sha": info.sha,
                    "downloads": info.downloads,
                    "likes": info.likes,
                    "license": card.get("license"),
                    "last_modified": str(info.last_modified)[:10] if info.last_modified else None,
                    "gated": bool(info.gated),
                    "sample_files": files,
                    "url": f"https://huggingface.co/datasets/{info.id}",
                }
            )
        results[query] = entries
        print(f"=== {query} ({len(entries)}) ===")
        for e in entries:
            print(
                f"  {e['id']} | sha={str(e['sha'])[:10]} | dl={e['downloads']} | "
                f"likes={e['likes']} | lic={e['license']} | gated={e['gated']} | files={len(e['sample_files'])}"
            )

    out_path = Path("docs/hf_dataset_discovery.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved live discovery snapshot to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
