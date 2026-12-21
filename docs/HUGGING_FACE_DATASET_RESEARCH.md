# SAFE_WITH_ME — Hugging Face Dataset Research & Provenance Verification

**Date:** 2026-12-20  
**Phase:** Phase 6 — Cybersecurity Dataset Engineering  
**Primary Hub:** https://huggingface.co/datasets

## 1. Selection & Verification Criteria

Datasets were discovered live via `huggingface_hub.HfApi` (`scripts/discover_hf_datasets.py`, `scripts/inspect_hf_candidates.py`) and cross-checked against original university/publisher publications. Every candidate is assigned an explicit status:

- **`VERIFIED`**: Original publisher/academic provenance confirmed, license documented, commit SHA pinned, and contents/schema inspected. Eligible for primary evaluation.
- **`PARTIALLY_VERIFIED`**: Provenance traces to a recognized benchmark, but full download verification was deferred (e.g., multi-GB bandwidth constraint) or mirror license tag diverges from upstream terms.
- **`UNVERIFIED`**: Missing README, missing license, conflicting license, or ambiguous label semantics. Excluded from primary benchmark claims.

Raw dataset files are kept outside Git under `data/datasets/` (`.gitignore`).

---

## 2. Candidate Evaluation Summary

| Dataset | HF Repo ID | Pinned Revision (SHA) | Original Publisher | HF License Tag | Status | Downloaded Locally |
|---|---|---|---|---|---|---|
| **UNSW-NB15** (`train.csv`) | [`Mireu-Lab/UNSW-NB15`](https://huggingface.co/datasets/Mireu-Lab/UNSW-NB15) | `3eb02c4a0a29866b7abcb5ef77c45cf4fcc8f6b0` | UNSW Canberra Cyber Range Lab (Moustafa & Slay, MilCIS 2015) | `gpl-3.0` (mirror) | **`VERIFIED`** | Yes (`15,380,800` B) |
| **LogTriage Security Log Samples** (`manifest.csv`) | [`logtriage/security-log-samples`](https://huggingface.co/datasets/logtriage/security-log-samples) | `852d1f7684431947b7e325a7e3f798129c34e6cb` | LogTriage (official publisher account, `LICENSE` + `CITATION.cff`) | `cc-by-4.0` | **`VERIFIED`** | Yes (`27,800` B) |
| **CICIDS2017** | [`c01dsnap/CIC-IDS2017`](https://huggingface.co/datasets/c01dsnap/CIC-IDS2017) | `4e9edfa727f800b6f595bc2ee7420527156562b2` | UNB Canadian Institute for Cybersecurity (Sharafaldin et al., ICISSP 2018) | `other` (`LICENSE` file) | **`VERIFIED`** | Cataloged only (multi-CSV, 50–215 MB each) |
| **CSE-CIC-IDS2018** (BCCC) | [`init5iv3/BCCC-CSE-CIC-IDS2018`](https://huggingface.co/datasets/init5iv3/BCCC-CSE-CIC-IDS2018) | `bcdc020ea93d544ba7a25408c9511734365f519b` | CSE & UNB CIC, enhanced by York University BCCC | `mit` (mirror mismatch) | **`PARTIALLY_VERIFIED`** | Cataloged only (chunks up to 3.2 GB) |
| **CTU-13 Suricata Alerts** (`test.jsonl`) | [`mldiakhame/suricata-alerts-ctu-13`](https://huggingface.co/datasets/mldiakhame/suricata-alerts-ctu-13) | `6e3c25e17d43e57bbc22b2d181d5030a3181df47` | Third-party mirror derived from Stratosphere CTU-13 | *None specified* | **`UNVERIFIED`** | Yes (`1,065,683` B, excluded from primary eval) |
| **BoT-IoT** | [`praveet/Bot-IOT_LLM`](https://huggingface.co/datasets/praveet/Bot-IOT_LLM) | `ce25d27f1d9720f0c9dc421944ce206beea08be7` | UNSW Canberra Cyber Range Lab (Koroniotis et al., FGCS 2019) | `mit` (conflicts w/ academic-only) | **`UNVERIFIED`** | No |

Additional Hugging Face candidates inspected and recorded in `docs/hf_candidates_inspected.json`: `lacg030175/UNSW-NB15`, `rdpahalavan/UNSW-NB15`, `rdpahalavan/CIC-IDS2017`, `yasirchemmakh/Cicids2017_Suricata_Logs`, `ameyjoshi8198/auth-log-db`.

---

## 3. Detailed Research Notes on Downloaded Datasets

### 3.1 `Mireu-Lab/UNSW-NB15` — `VERIFIED`
- **Original source:** https://research.unsw.edu.au/projects/unsw-nb15-dataset
- **Citation:** Moustafa, N., & Slay, J. (2015). *UNSW-NB15: a comprehensive data set for network intrusion detection systems*. MilCIS 2015.
- **Local file:** `data/datasets/unsw_nb15_train.csv` (`15,380,800` bytes)
- **SHA-256:** `734fe6642edf758f7c94d7d9149426b49d202fe8e7bf0bef47392489c3c0a559` (verified)
- **Why selected:** Established academic intrusion-detection benchmark covering `Normal`, `Exploits`, `DoS`, `Fuzzers`, `Reconnaissance`, `Analysis`, `Shellcode`, `Backdoor`, and `Worms`.
- **Schema & limitations:** Official pre-split ML CSV (`82,332` rows, 45 columns; UTF-8 BOM handled via `utf-8-sig`). Contains **no raw IP addresses, ports, or timestamps**, and numeric flow features cannot directly trigger signature/keyword SOC rules. Note also the license discrepancy: HF mirror declares `gpl-3.0`, whereas UNSW Canberra publishes the original for academic research.
- **Contribution to SAFE_WITH_ME:** Validates CSV ingestion, label taxonomy mapping across 9 original attack categories, quality profiling, missing-core-field detection, and honest zero-tuning evaluation reporting.

### 3.2 `logtriage/security-log-samples` — `VERIFIED`
- **Original source:** https://huggingface.co/datasets/logtriage/security-log-samples
- **Uploader status:** Official publisher account (paired GitHub repository, `LICENSE`, and `CITATION.cff`).
- **License:** `CC-BY-4.0`.
- **Local file:** `data/datasets/logtriage_manifest.csv` (`27,800` bytes)
- **SHA-256:** `f38ec0d1f26320b47d90bf5663f8119b1ee87f01a3bb489beb67ca2d7dff9a18` (verified)
- **Why selected:** Cleanly licensed, balanced (`60` malicious / `54` benign) reference catalog spanning 50+ defensive security log formats with Sigma rule references.
- **Schema & limitations:** `manifest.csv` is the **index table** (`path, format, format_name, category, label, bytes, lines, sha256, sigma_rules, reference`), not raw log lines. Consequently, no timestamps/IPs/raw payloads are present (`sigma_rules` missing on 47 rows).
- **Contribution to SAFE_WITH_ME:** Validates balanced binary ground-truth mapping, missing-field reporting, reproducible splitting, and primary-eligible evaluation gating.

### 3.3 `mldiakhame/suricata-alerts-ctu-13` — `UNVERIFIED`
- **Upstream reference:** https://www.stratosphereips.org/datasets-ctu13
- **Local file:** `data/datasets/ctu13_suricata_test.jsonl` (`1,065,683` bytes)
- **SHA-256:** `88b390a435879d543c3605739fb289af956660f5c2b6a3b321897f07f4cae498` (verified)
- **Critical inspection finding:** Despite the repository name, the records contain `[INST]` LLM **alert-correlation prompt pairs** whose `label` (`NO`: 268, `YES`: 118 after deduplication) indicates *whether two alerts are correlated*, **not** whether traffic is malicious or benign. Furthermore, `test.jsonl` contains **150 duplicate rows** (`536` seen → `386` unique imported), and the HF repo has no README or license declaration.
- **Why retained as `UNVERIFIED`:** Demonstrates SAFE_WITH_ME's refusal to blindly map ambiguous labels (`YES`/`NO` → `unknown`), SHA-256 deduplication in action, and explicit exclusion from primary benchmark evaluation (`is_primary_eligible = false`).
