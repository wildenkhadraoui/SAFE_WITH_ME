# SAFE_WITH_ME — Dataset Sources, Licenses & Redistribution Policy

**Last Updated:** 2026-12-20

SAFE_WITH_ME never assumes a cybersecurity dataset is free for unrestricted redistribution. All raw downloaded dataset files live under `data/datasets/` which is excluded from version control via `.gitignore`.

| Dataset | Publisher / Source URL | Format | License & Usage Restrictions | Available Labels | Known Limitations | Intended Defensive Use |
|---|---|---|---|---|---|---|
| **CICIDS2017** | UNB Canadian Institute for Cybersecurity — https://www.unb.ca/cic/datasets/ids-2017.html | CSV / PCAP | Free for academic, research, and commercial use with mandatory citation (Sharafaldin et al., ICISSP 2018). | `BENIGN`, `DDoS`, `PortScan`, `FTP-Patator`, `SSH-Patator`, `Bot`, Web Attacks, Infiltration, Heartbleed | Class imbalance and documented CICFlowMeter labeling artifacts in literature. | Future flow/portscan/brute-force evaluation. |
| **CSE-CIC-IDS2018** | CSE & UNB CIC (BCCC-enhanced) — https://www.unb.ca/cic/datasets/ids-2018.html | CSV / Parquet | UNB citation required. Note: HF mirror `init5iv3/BCCC-CSE-CIC-IDS2018` declares `mit`, which may not override upstream terms. | Benign & multi-class IDS attacks | Multi-GB size; third-party mirror license mismatch. | Deferred until larger bandwidth/storage available. |
| **UNSW-NB15** | UNSW Canberra Cyber Range Lab — https://research.unsw.edu.au/projects/unsw-nb15-dataset | CSV / PCAP | Free for academic research (Moustafa & Slay, MilCIS 2015); HF mirror `Mireu-Lab/UNSW-NB15` declares `gpl-3.0`. Verify terms before commercial redistribution. | `Normal`, `Exploits`, `DoS`, `Fuzzers`, `Reconnaissance`, `Analysis`, `Shellcode`, `Backdoor`, `Worms` + binary `label` (`0`/`1`) | Pre-split ML CSV omits raw IP addresses, ports, and timestamps. First 5,000 rows show skew toward attack classes. | Verified Phase 6 schema, label taxonomy, quality, and zero-tuning evaluation test. |
| **BoT-IoT** | UNSW Canberra Cyber Range Lab — https://research.unsw.edu.au/projects/bot-iot-dataset | CSV / PCAP | Academic research only (Koroniotis et al., FGCS 2019). HF mirror `praveet/Bot-IOT_LLM` declares `mit` (conflict). | DDoS, DoS, Recon, Theft, Normal | Mirror provenance is weak and license conflicts with upstream. | Marked `UNVERIFIED`; do not use until fetched from official UNSW archive. |
| **LogTriage Security Log Samples** | LogTriage — https://huggingface.co/datasets/logtriage/security-log-samples | CSV / JSON / Logs | **`CC-BY-4.0`** (verified via repository `LICENSE` + `CITATION.cff`). | `benign`, `malicious` across 50+ formats | `manifest.csv` is index metadata, not raw log bodies. | Verified Phase 6 balanced binary catalog & quality profiling. |
| **CTU-13 Suricata Alerts Mirror** | Stratosphere CTU-13 (upstream: https://www.stratosphereips.org/datasets-ctu13) | JSONL | **UNSPECIFIED** on HF mirror `mldiakhame/suricata-alerts-ctu-13`. | `YES` / `NO` (alert-correlation prompt labels, **not** malicious/benign) | Missing README/license, 150 duplicate rows in `test.jsonl`, non-intrusion label semantics. | Marked `UNVERIFIED`; deduplication & safety-gating test only. |
| **Public Windows Event Logs** | e.g., EVTX Attack Samples / Mordor (future inspection) | EVTX / JSON | Must verify per-repo license before importing. | Event-level attack tags | Not yet downloaded or verified in Phase 6. | Planned for future host-telemetry rule evaluation. |

## Redistribution Checklist

1. Never commit `data/datasets/` or copyrighted raw archives to GitHub.
2. Always record exact Hugging Face repository ID, commit SHA, SHA-256 hash, original URL, and license name in `dataset_registry`.
3. Only `VERIFIED` datasets with `source_kind = "public_benchmark"` evaluated on the held-out `test` split receive `is_primary_eligible = true`.
