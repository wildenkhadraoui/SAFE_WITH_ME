# SAFE_WITH_ME — Detection Evaluation Methodology

## 1. Purpose

This document defines how Phase 6 evaluates SAFE_WITH_ME's existing production detection rules (`backend/app/detection/rules.py`) against labeled datasets **without modifying rule thresholds** and **without mixing synthetic data with public benchmarks**.

## 2. Normalized Label Taxonomy

Original dataset labels are **always preserved** in `dataset_records.original_label`. Normalized labels map conservatively into:

- **`benign`**: Negative class (e.g., `0`, `Normal`, `Benign`, `Legitimate`, `Background`).
- **`suspicious`**: Positive class (e.g., `Reconnaissance`, `PortScan`, `Fuzzers`, `Analysis`, `Anomaly`).
- **`malicious`**: Positive class (e.g., `1`, `Exploits`, `DoS`, `DDoS`, `Backdoor`, `Shellcode`, `Worms`, `SSH-Patator`, `FTP-Patator`, `Bot`).
- **`unknown`**: Explicitly **excluded** from binary metrics and counted in `excluded_unknown_labels` (e.g., missing labels or ambiguous correlation verdicts like `YES`/`NO`).

## 3. Reproducible Splitting & Leakage Prevention

Implemented in `backend/app/datasets/quality.py`:

- Default ratios: **70% train / 15% validation / 15% test** (`seed = 42`).
- **Temporal ordering:** When 100% of stored records have valid timestamps and `prefer_temporal = true`, records are sorted chronologically before splitting (`temporal_chronological`) to prevent future-to-past leakage.
- **Seeded random fallback:** When timestamps are absent, records are shuffled deterministically with `random.Random(seed)` (`random_seeded_deduplicated`).
- **Duplicate leakage guarantee:** Because `dataset_records` enforces a unique `(dataset_id, record_hash)` index, `cross_split_duplicate_hashes` is explicitly computed and verified to be **`0`**.

## 4. Metrics & Eligibility Gating

Positive class = `{malicious, suspicious}`; Negative class = `{benign}`.

- `Precision = TP / (TP + FP)` (`null` when `TP + FP = 0`)
- `Recall = TP / (TP + FN)` (`null` when `TP + FN = 0`)
- `F1 = 2 * (Precision * Recall) / (Precision + Recall)`
- `Accuracy = (TP + TN) / (TP + FP + TN + FN)`
- `FPR = FP / (FP + TN)` (`null` when `FP + TN = 0`)

An evaluation is flagged **`is_primary_eligible = true`** only when ALL three conditions hold:
1. `verification_status == "VERIFIED"`
2. `source_kind == "public_benchmark"`
3. `split_evaluated == "test"`

## 5. Rule Applicability (`APPLICABLE` vs `NOT_APPLICABLE`)

Before computing aggregate metrics, `backend/app/datasets/evaluator.py` checks every enabled production rule against the dataset's full telemetry schema (up to 2,000 stored records, so benign-only test folds on an SSH dataset still evaluate TN/FP accurately):

- Rules whose required `source_system`, event categories, or telemetry fields (IPs, timestamps, process/user context, signatures) are absent are explicitly flagged **`NOT_APPLICABLE`** with a reason string, excluded from aggregate firing, and assigned `null` metrics.
- If **0 / 7 rules** are applicable (e.g., numeric ML flow CSVs like UNSW-NB15 `train.csv` or metadata tables like LogTriage `manifest.csv`), aggregate Precision/Recall/F1/Accuracy/FPR are reported as **`N/A`** and `is_primary_eligible` is forced to **`false`**.
- Conversely, when real raw host/IDS logs are parsed through SAFE_WITH_ME's native Phase 2 parsers (`linux.py`, `suricata.py`, `wazuh.py`, `windows.py`), applicable rules are evaluated honestly without modifying thresholds. Severe class imbalance (`>80%` or `<20%` positive rate) emits an explicit warning in `limitations`.
