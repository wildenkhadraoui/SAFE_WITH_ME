"""Inspect candidate Hugging Face cybersecurity dataset cards, files, and metadata."""

from __future__ import annotations

import json
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

REPOS = [
    "Mireu-Lab/UNSW-NB15",
    "lacg030175/UNSW-NB15",
    "rdpahalavan/UNSW-NB15",
    "rdpahalavan/CIC-IDS2017",
    "c01dsnap/CIC-IDS2017",
    "init5iv3/BCCC-CSE-CIC-IDS2018",
    "praveet/Bot-IOT_LLM",
    "yasirchemmakh/Cicids2017_Suricata_Logs",
    "mldiakhame/suricata-alerts-ctu-13",
    "logtriage/security-log-samples",
    "ameyjoshi8198/auth-log-db",
]


def main() -> int:
    api = HfApi()
    out: list[dict] = []
    for repo in REPOS:
        try:
            info = api.dataset_info(repo, files_metadata=True)
            card = info.card_data.to_dict() if info.card_data else {}
            files = [
                {"name": s.rfilename, "size_mb": round((s.size or 0) / 1024 / 1024, 2)}
                for s in (info.siblings or [])
                if s.rfilename != ".gitattributes"
            ][:10]
            readme_head = ""
            if any(f["name"].lower() == "readme.md" for f in files):
                try:
                    p = hf_hub_download(repo_id=repo, filename="README.md", repo_type="dataset")
                    readme_head = Path(p).read_text(encoding="utf-8", errors="replace")[:700]
                except Exception as exc:  # noqa: BLE001
                    readme_head = f"[readme fetch failed: {exc.__class__.__name__}]"
            rec = {
                "repo_id": info.id,
                "author": info.author,
                "sha": info.sha,
                "downloads": info.downloads,
                "likes": info.likes,
                "license": card.get("license"),
                "gated": bool(info.gated),
                "last_modified": str(info.last_modified)[:10] if info.last_modified else None,
                "files": files,
                "readme_excerpt": readme_head,
            }
            out.append(rec)
            print(
                f"{info.id} | sha={str(info.sha)[:10]} | lic={card.get('license')} | "
                f"dl={info.downloads} | files={[(f['name'], f['size_mb']) for f in files[:4]]}"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"{repo} | ERROR: {exc}")

    Path("docs/hf_candidates_inspected.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
