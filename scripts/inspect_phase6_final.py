"""Inspect LogTriage sample files, Cowrie/Wazuh/PowerShell HF repos, and full UNSW-NB15 stats."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]

REPOS_TO_INSPECT = [
    "elsiddik/cowrie-ssh-telnet-honeypot-telemetry",
    "kholil-lil/wazuh-alerts",
    "Yusheng88/wazuh-alert-analyst-v3",
    "rr4433/Powershell_Malware_Detection_Dataset",
    "MegaBites-AI/Windows-powershell",
]


def _readme(rid: str, limit: int = 1600) -> str:
    try:
        p = hf_hub_download(repo_id=rid, filename="README.md", repo_type="dataset")
        return Path(p).read_text(encoding="utf-8", errors="replace")[:limit]
    except Exception:  # noqa: BLE001
        return ""


def main() -> None:
    api = HfApi()

    # 1. Inspect LogTriage sample paths matching SAFE_WITH_ME Phase 3 rules
    lt_info = api.dataset_info("logtriage/security-log-samples", files_metadata=True)
    lt_paths = [
        {"path": s.rfilename, "size_bytes": s.size or 0}
        for s in (lt_info.siblings or [])
        if s.rfilename.startswith("samples/")
    ]
    print(f"=== logtriage/security-log-samples samples/ count: {len(lt_paths)} ===")
    interesting_tokens = ("auth-log", "sysmon", "windows", "win-", "powershell", "suricata", "auditd", "wazuh", "ssh", "ossec", "defender", "zeek", "snort")
    lt_matching = [
        x for x in lt_paths if any(t in x["path"].lower() for t in interesting_tokens)
    ]
    for item in lt_matching:
        print(f"  {item['path']} ({item['size_bytes']} B)")

    # 2. Inspect candidate repos
    details: list[dict[str, Any]] = []
    for rid in REPOS_TO_INSPECT:
        try:
            info = api.dataset_info(rid, files_metadata=True)
            card = getattr(info, "card_data", None)
            card_dict = card.to_dict() if hasattr(card, "to_dict") else (card if isinstance(card, dict) else {})
            siblings = [
                {"name": s.rfilename, "size_mb": round((s.size or 0) / (1024 * 1024), 3)}
                for s in (info.siblings or [])
            ]
            rm = _readme(rid)
            rec = {
                "repo_id": rid,
                "sha": info.sha,
                "downloads": info.downloads,
                "likes": info.likes,
                "gated": bool(info.gated),
                "license": card_dict.get("license"),
                "last_modified": str(info.last_modified)[:10],
                "files": siblings[:20],
                "readme_excerpt": rm,
            }
            details.append(rec)
            print(f"\n=== {rid} (sha={info.sha[:12]}, dl={info.downloads}, lic={rec['license']}, last={rec['last_modified']}) ===")
            print("  Files:", [f"{f['name']} ({f['size_mb']} MB)" for f in siblings[:8]])
            print("  README:", rm[:350].replace("\n", " "))
        except Exception as exc:  # noqa: BLE001
            print(f"[ERR] {rid}: {exc}")

    # 3. Full UNSW-NB15 train.csv class distribution (all 82,332 rows!)
    unsw_path = ROOT / "data" / "datasets" / "unsw_nb15_train.csv"
    attack_counts: Counter[str] = Counter()
    bin_counts: Counter[str] = Counter()
    total_rows = 0
    if unsw_path.exists():
        with unsw_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                total_rows += 1
                attack_counts[row.get("attack_cat", "").strip()] += 1
                bin_counts[row.get("label", "").strip()] += 1
        print(f"\n=== Full UNSW-NB15 train.csv distribution ({total_rows} rows) ===")
        print("  Binary label:", dict(bin_counts))
        print("  attack_cat:", dict(attack_counts.most_common()))

    out = {
        "logtriage_matching_samples": lt_matching,
        "logtriage_all_sample_count": len(lt_paths),
        "candidates": details,
        "unsw_full_distribution": {
            "total_rows": total_rows,
            "binary_label": dict(bin_counts),
            "attack_cat": dict(attack_counts),
        },
    }
    out_path = ROOT / "docs" / "hf_phase6_final_inspection.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved -> {out_path}")


if __name__ == "__main__":
    main()
