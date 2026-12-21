"""Inspect promising host-log, Sysmon, Linux SSH, Wazuh, and Suricata HF candidates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]

EXTRA_QUERIES = ["powershell", "suricata", "windows security", "ssh", "openssh", "linux log", "ids", "cybersecurity"]

INSPECT_REPOS = [
    "logtriage/security-log-samples",
    "bolu61/loghub_2",
    "YvanCarre/Loghub_dataset",
    "kholil-lil/wazuh-alerts",
    "Yusheng88/wazuh-alert-analyst-v3",
    "wy777/wazuh-alerts",
    "ruf0x/wazuh-alerts",
    "yasirchemmakh/Cicids2017_Suricata_Logs",
]


def _get_readme_excerpt(repo_id: str, max_chars: int = 900) -> str:
    try:
        path = hf_hub_download(repo_id=repo_id, filename="README.md", repo_type="dataset")
        return Path(path).read_text(encoding="utf-8", errors="replace")[:max_chars]
    except Exception:  # noqa: BLE001
        return ""


def main() -> None:
    api = HfApi()

    extra_found: dict[str, dict[str, Any]] = {}
    for q in EXTRA_QUERIES:
        try:
            for ds in api.list_datasets(search=q, sort="downloads", limit=8):
                rid = ds.id
                if rid not in extra_found:
                    extra_found[rid] = {
                        "repo_id": rid,
                        "downloads": getattr(ds, "downloads", 0) or 0,
                        "likes": getattr(ds, "likes", 0) or 0,
                        "query": q,
                    }
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] query={q!r}: {exc}")

    # Filter extra hits likely relevant to logs/SOC/security
    keywords = ("log", "ssh", "sysmon", "win", "suricata", "powershell", "evtx", "ids", "wazuh", "cic", "unsw", "attack", "soc", "siem", "auth")
    relevant_extra = [
        v for v in sorted(extra_found.values(), key=lambda x: x["downloads"], reverse=True)
        if any(k in v["repo_id"].lower() for k in keywords)
    ][:20]
    print("=== Additional relevant HF repos ===")
    for r in relevant_extra:
        print(f"  {r['repo_id']} | dl={r['downloads']} likes={r['likes']} q={r['query']}")

    inspected: list[dict[str, Any]] = []
    for rid in INSPECT_REPOS:
        try:
            info = api.dataset_info(rid, files_metadata=True)
            siblings = [
                {
                    "name": s.rfilename,
                    "size_mb": round((s.size or 0) / (1024 * 1024), 4),
                    "size_bytes": s.size or 0,
                }
                for s in (info.siblings or [])
            ]
            card = getattr(info, "card_data", None)
            card_dict = card.to_dict() if hasattr(card, "to_dict") else (card if isinstance(card, dict) else {})
            rec = {
                "repo_id": rid,
                "author": info.author,
                "sha": info.sha,
                "downloads": info.downloads,
                "likes": info.likes,
                "gated": bool(info.gated),
                "license": card_dict.get("license"),
                "last_modified": str(info.last_modified)[:10],
                "file_count": len(siblings),
                "files_sample": siblings[:40],
                "readme_excerpt": _get_readme_excerpt(rid),
            }
            inspected.append(rec)
            print(
                f"\n[{rid}] sha={info.sha[:12]} dl={info.downloads} lic={rec['license']} "
                f"files={len(siblings)} last={rec['last_modified']}"
            )
            for f in siblings[:10]:
                print(f"    - {f['name']} ({f['size_mb']} MB)")
        except Exception as exc:  # noqa: BLE001
            print(f"[ERR] {rid}: {exc}")

    # Check specifically what files LogTriage has in samples/
    lt_files = [
        f["name"]
        for rec in inspected
        if rec["repo_id"] == "logtriage/security-log-samples"
        for f in rec["files_sample"]
    ]
    if not any("samples/" in x for x in lt_files):
        try:
            lt_info = api.dataset_info("logtriage/security-log-samples", files_metadata=True)
            all_lt = [s.rfilename for s in (lt_info.siblings or [])]
            print(f"\nLogTriage total files on HF: {len(all_lt)}")
            print("  Sample paths:", all_lt[:15])
        except Exception as exc:  # noqa: BLE001
            print(f"  LogTriage check error: {exc}")

    out = {"extra_relevant": relevant_extra, "inspected": inspected}
    out_path = ROOT / "docs" / "hf_host_log_inspected.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved -> {out_path}")


if __name__ == "__main__":
    main()
