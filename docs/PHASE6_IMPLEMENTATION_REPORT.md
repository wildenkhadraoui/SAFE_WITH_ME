# SAFE_WITH_ME — Phase 6 Implementation & Final Scientific Validation Report

**Phase:** Phase 6 — Cybersecurity Dataset Engineering & Detection Evaluation  
**Date:** 2026-12-20  
**Status:** Phase 6 Final Validation Completed (**Docker Desktop / PostgreSQL offline — pending live migration test**)  
**Phase 7 Started:** **No** (awaiting approval)

---

## A. Implementation Completed

- **Curated Hugging Face Dataset Catalog** (`backend/app/datasets/catalog.py`) — **10 live-inspected entries** covering network IDS flows, Linux auth/SSH, Suricata EVE JSON, Wazuh alerts, Sysmon XML, Windows Security EVTX XML, and PowerShell scripts, each with pinned commit SHA, publisher cross-check, license notes, and explicit `VERIFIED` / `PARTIALLY_VERIFIED` / `UNVERIFIED` status.
- **Database Schema & Alembic Migration** (`0006_phase6_datasets`) — `dataset_registry`, `dataset_records`, `dataset_evaluations` (offline PostgreSQL DDL verified via `alembic upgrade head --sql`).
- **Safe Multi-Format Importer** (`backend/app/datasets/importer.py`) — CSV, JSON, JSONL, TXT; bounded upload read (HTTP `413`); extension allowlist (HTTP `422`); path-traversal stripping; `utf-8-sig` BOM handling; SHA-256 deduplication; **reproducible stratified sampling** (`sampling_strategy="stratified" | "sequential" | "full"`, `sampling_seed=42`) recording both `full_population_label_distribution` and `sampled_label_distribution`.
- **Wazuh Normalization Fix** (`backend/app/integrations/wazuh.py`) — Resolved a genuine schema-loss bug discovered during raw log evaluation where `category = groups[0]` discarded semantic Wazuh groups (`"sshd"`, `"authentication_failed"`, `"syscheck"`, `"sudo"`) in favor of `"syslog"`. Mapped strictly from official Wazuh `rule.groups` without changing any Phase 3 detection rule threshold.
- **Label Taxonomy & CSV Export Safety** (`backend/app/datasets/taxonomy.py`) — Conservative mapping into `benign` / `suspicious` / `malicious` / `unknown` (preserving original labels) + CWE-1236 formula-injection neutralization (`sanitize_csv_cell`).
- **Rule Applicability Gating & Evaluation Engine** (`backend/app/datasets/evaluator.py`) — Evaluates dataset-level rule applicability (`APPLICABLE` vs `NOT_APPLICABLE` with explicit reason) against all stored records (so benign-only folds on SSH datasets still score TN/FP faithfully). `is_primary_eligible` requires: `verification_status == "VERIFIED"`, `source_kind == "public_benchmark"`, `split_evaluated == "test"`, and `applicable_rule_count > 0`. Emits explicit severe class-imbalance warnings (`>80%` or `<20%`) and sample sizes.
- **Frontend Dataset Intelligence Page** (`frontend/src/pages/DatasetIntelligencePage.tsx`) — Updated per-rule evaluation table with `APPLICABLE` / `NOT_APPLICABLE` badges, `title` tooltip reasons, and `—` placeholders for inapplicable rules.
- **Future AI Evaluation Interface** (`GET /api/v1/datasets/{id}/ai-examples`) — Passive-data export for future Phases 7–8 (no fine-tuning performed).

---

## B. Dataset Verification Completed (Hugging Face Cross-Checks)

| Dataset / Repo ID | Pinned Revision (SHA) | Publisher & Original Source | License | Status | Notes |
|---|---|---|---|---|---|
| `Mireu-Lab/UNSW-NB15` | `3eb02c4a0a29866b7abcb5ef77c45cf4fcc8f6b0` | UNSW Canberra (Moustafa & Slay, MilCIS 2015) | Academic (HF mirror declares `gpl-3.0`) | **`VERIFIED`** | Downloaded `train.csv` (82,332 rows, SHA-256 verified). Pre-split ML CSV lacks IPs/timestamps/signatures. |
| `logtriage/security-log-samples` | `852d1f7684431947b7e325a7e3f798129c34e6cb` | LogTriage (official account, `LICENSE` + `CITATION.cff`) | **`CC-BY-4.0`** | **`VERIFIED`** | Downloaded `manifest.csv` **plus 11 paired raw host/IDS log samples** (Linux `auth.log`, Suricata EVE, Wazuh JSON, Sysmon XML, Windows EVTX XML). Uses RFC 5737 documentation IPs (`198.51.100.x`) — illustrative paired benchmark samples, not production telemetry. |
| `c01dsnap/CIC-IDS2017` | `4e9edfa727f800b6f595bc2ee7420527156562b2` | UNB CIC (Sharafaldin et al., ICISSP 2018) | Citation required (`LICENSE`) | **`VERIFIED`** | Cataloged only (50–215 MB/CSV). |
| `Yusheng88/wazuh-alert-analyst-v3` | `b5439621dfe6f4360ec5feb6a135fefa7a31fb04` | Yusheng88 / Patupi1 (GitHub repo) | `CC-BY-4.0` (synthetic) | **`VERIFIED`** *(synthetic)* | Explicitly labeled synthetic with 30% prompt-injection rate — reserved for future AI safety tests, NOT detection recall. |
| `init5iv3/BCCC-CSE-CIC-IDS2018` | `bcdc020ea93d544ba7a25408c9511734365f519b` | CSE & UNB CIC (York BCCC) | UNB citation (mirror declares `mit`) | **`PARTIALLY_VERIFIED`** | Cataloged only (multi-GB Parquet chunks). |
| `elsiddik/cowrie-ssh-telnet-honeypot-telemetry` | `6f1f6ea80fdb845fcc4dc89b4010201a9b8318d8` | elsiddik (Cowrie honeypot publisher) | `CC-BY-NC-SA-4.0` (gated) | **`PARTIALLY_VERIFIED`** | High-volume real SSH/Telnet honeypot telemetry; gated on HF (requires manual license acceptance). |
| `kholil-lil/wazuh-alerts` | `35c6d8596153a36b113589499b45c998290bd6a0` | Individual contributor (live Wazuh export) | `MIT` (HF card) | **`PARTIALLY_VERIFIED`** | Standard Wazuh alert schema; lacks independent academic labeling methodology. |
| `mldiakhame/suricata-alerts-ctu-13` | `6e3c25e17d43e57bbc22b2d181d5030a3181df47` | Third-party mirror (Stratosphere CTU-13) | **Unspecified** | **`UNVERIFIED`** | No README/license; labels (`YES`/`NO`) are alert-correlation prompt verdicts, not malicious/benign; 150 duplicate rows in `test.jsonl`. |
| `praveet/Bot-IOT_LLM` | `ce25d27f1d9720f0c9dc421944ce206beea08be7` | Third-party mirror (UNSW BoT-IoT) | `mit` (conflicts w/ academic-only) | **`UNVERIFIED`** | Excluded from primary evaluation. |
| `rr4433/Powershell_Malware_Detection_Dataset` | `f1cc55e05f89eb679d515d400b1a74559b42e705` | Third-party HF uploader | **Unspecified** | **`UNVERIFIED`** | 7.36 GB; missing README/provenance/license. Excluded. |

---

## C. UNSW-NB15 Sampling Fix (Sequential Skew → Reproducible Stratified Sample)

Full `train.csv` population (**82,332 rows**, SHA-256 `734fe6642edf758f7c94d7d9149426b49d202fe8e7bf0bef47392489c3c0a559`):
- Binary: `Normal` = **37,000 (44.94%)**, Attacks = **45,332 (55.06%)**.
- Original `attack_cat`: `Normal=37,000`, `Generic=18,871`, `Exploits=11,132`, `Fuzzers=6,062`, `DoS=4,089`, `Reconnaissance=3,496`, `Analysis=677`, `Backdoor=583`, `Shellcode=378`, `Worms=44`.

Comparison of `n = 5,000` import strategies:
- **Prior sequential slice (biased — discarded):** `Normal=243 (4.86%)`, completely missed `Generic` (`0/18,871`)!
- **New stratified sample (`seed=42`, `sampling_strategy="stratified"`):** `Normal=2,247 (44.94%)`, `Generic=1,146`, `Exploits=676`, `Fuzzers=368`, `DoS=248`, `Reconnaissance=212`, `Analysis=41`, `Backdoor=36`, `Shellcode=23`, `Worms=3` (total `5,000`, `duplicates=0`, `rejected=0`, `cross_split_duplicate_hashes=0`). Normalized: `benign=2,247`, `malicious=2,132`, `suspicious=621`.

---

## D. Evaluation Completed — Real Raw Host & IDS Log Samples (`logtriage/security-log-samples`, `CC-BY-4.0`)

Parsed through SAFE_WITH_ME's **actual Phase 2 parsers** (`0` parse errors across all 112 events) and evaluated against **unmodified Phase 3 detection rules**. Full output: [docs/phase6_final_validation_results.json](phase6_final_validation_results.json).

| Telemetry Type | Records (`benign` / `malicious`) | Parse Errors | Applicable Rules | TP / FP / TN / FN | Precision | Recall | F1 | Accuracy | FPR | Primary Eligible |
|---|---|---|---|---|---|---|---|---|---|---|
| **Linux `auth.log`** | 47 (20 / 27) | 0 | 2 / 7 | `25 / 4 / 16 / 2` | 86.2% | 92.6% | 89.3% | 87.2% | 20.0% | No *(split=`all`, small n)* |
| **Suricata EVE JSON** | 14 (6 / 8) | 0 | 2 / 7 | `4 / 0 / 6 / 4` | 100.0% | 50.0% | 66.7% | 71.4% | 0.0% | No *(split=`all`, small n)* |
| **Sysmon XML** | 8 (3 / 5) | 0 | 4 / 7 | `2 / 0 / 3 / 3` | 100.0% | 40.0% | 57.1% | 62.5% | 0.0% | No *(split=`all`, small n)* |
| **Wazuh JSON** *(after `rule.groups` fix)* | 9 (3 / 6) | 0 | 6 / 7 | `3 / 2 / 1 / 3` | 60.0% | 50.0% | 54.6% | 44.4% | 66.7% | No *(split=`all`, small n)* |
| **Windows Security EVTX XML** | 34 (7 / 27) | 0 | 2 / 7 | `13 / 0 / 7 / 14` | 100.0% | 48.2% | 65.0% | 58.8% | 0.0% | No *(split=`all`, small n)* |

**Key scientific observations (no thresholds modified):**
- **Wazuh fix impact:** Before fixing `map_wazuh_alert_to_event` (`groups[0]="syslog"` bug), Wazuh scored `TP=0, FP=0, TN=3, FN=6` (Recall `0.0%`). After mapping semantic `rule.groups`, **`RULE-SSH-BRUTE-FORCE` achieved `TP=3, FP=0, TN=3, FN=3` (`P=100%, R=50%, F1=66.7%, FPR=0%`)**. The 2 FPs came from benign `syscheck`/`sudo` records triggering informational low-severity audit rules (`RULE-FILE-INTEGRITY`, `RULE-PRIVILEGE-SUDO`).
- **Linux `auth.log`:** `RULE-SSH-BRUTE-FORCE` alone achieved `TP=22, FP=0, TN=20, FN=5` (`P=100%, R=81.5%, F1=89.8%, FPR=0%`). The 4 FPs came from benign `sudo` lines hitting `RULE-PRIVILEGE-SUDO`.
- **Suricata, Sysmon & Windows EVTX:** `0%` false-positive rate across all three! Missed malicious rows (`FN`) represent attack types **not yet covered by Phase 3 rules** (SQLi/HTTP/DNS on Suricata, LSASS thread injection EventID 8 on Sysmon, Kerberoasting EventID 4769 on Windows EVTX) plus benign/context lines inside file-level labeled malicious files.

---

## E. Evaluation Explicitly Marked `NOT_APPLICABLE`

| Dataset | Reason | Applicable Rules | Aggregate Metrics | Primary Eligible |
|---|---|---|---|---|
| `Mireu-Lab/UNSW-NB15` (`train.csv`, 5,000 stratified / 82,332) | Pre-split numeric ML flow CSV lacks IP addresses, timestamps, process/user context, and native log/IDS signatures. | **0 / 7** | **N/A** (intentionally suppressed) | **No** |
| `logtriage/security-log-samples` (`manifest.csv`, 114 rows) | Index metadata CSV, not raw log lines. | **0 / 7** | **N/A** | **No** |
| `mldiakhame/suricata-alerts-ctu-13` (`test.jsonl`, 386 unique / 536) | `UNVERIFIED` (missing README/license), 150 duplicates, `YES`/`NO` alert-correlation prompt labels (`386` excluded as `unknown`). | **0 / 7** | **N/A** | **No** |

---

## F. Regression Testing, Lint, Build & Security Results

- **Backend Pytest:** `backend\.venv\Scripts\pytest.exe tests -v` → **`35 passed in 10.16s`** (including `test_stratified_sampling_preserves_class_distribution` and the new Wazuh `rule.groups` mapping assertion).
- **Ruff:** `All checks passed!` across `app`, `tests`, and all 8 Phase 6 research/evaluation scripts.
- **Frontend Vitest:** `npm.cmd --prefix frontend test -- --run` → **`7 passed (7)`**.
- **Frontend production build:** `npm.cmd --prefix frontend run build` → **`✓ built in 8.26s`** (`dist/assets/index-30QGOnAX.js  677.76 kB`).
- **Static security check:** Zero matches for `eval(`, `exec(`, `pickle.`, `yaml.load(`, `subprocess.`, `shell=True`, or `THE_GARDIAN` across modified backend modules. CWE-1236 CSV sanitization, bounded HTTP `413` uploads, HTTP `422` extension gating, SHA-256 dedup, and audit logs verified.
- **Phases 1–5 regression:** All prior telemetry, detection, correlation, risk scoring, AI (Ollama mock + safety), and RAG (ChromaDB persistence + hybrid search) tests remain green.

---

## G. Operational Checks Pending

1. **Docker Desktop / PostgreSQL offline:** `docker info` returned `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`. Therefore, migration `0006_phase6_datasets` is verified via offline PostgreSQL DDL (`alembic upgrade head --sql`) and SQLite integration tests, **not yet applied to live PostgreSQL**. Once Docker Desktop is started manually, run:
   ```powershell
   docker compose up -d db
   Push-Location backend; .\.venv\Scripts\alembic.exe upgrade head; Pop-Location
   ```
2. **Large-scale real-world test split:** Paired LogTriage samples are small (`8–47` events each) with file-level labels and RFC 5737 IPs. For statistically powered primary benchmark claims in Phase 8, ingest larger labeled host/IDS corpora (e.g., gated Cowrie SSH telemetry after manual HF license acceptance, or official CICIDS2017/UNSW-NB15 PCAPs).
3. **Authentication & RBAC:** Not yet implemented — keep bound to `127.0.0.1`.
