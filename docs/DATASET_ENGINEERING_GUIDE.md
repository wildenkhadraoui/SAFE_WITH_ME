# SAFE_WITH_ME — Dataset Engineering Guide

## 1. Architecture Overview

Phase 6 introduces a modular dataset engineering pipeline inside `backend/app/datasets/` backed by three SQLAlchemy tables (`0006_phase6_datasets`):

- `dataset_registry`: Dataset metadata, Hugging Face repo ID + pinned commit SHA, original publisher/URL, license, `verification_status` (`VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED`), `source_kind` (`public_benchmark`, `synthetic`, `operational`), SHA-256 file hash, import/validation reports, quality report, and split metadata.
- `dataset_records`: Normalized records linked to `dataset_registry` (`ON DELETE CASCADE`), preserving `original_fields`, `original_label`, `normalized_label` (`benign`, `suspicious`, `malicious`, `unknown`), `label_source`, `record_hash` (unique per dataset), optional `timestamp`, and `split` (`unassigned`, `train`, `validation`, `test`).
- `dataset_evaluations`: Saved detection-rule evaluation runs with overall metrics, confusion matrix, per-rule breakdown, `is_primary_eligible`, and explicit limitations.

## 2. Supported Formats & Import Safety

Supported formats: `.csv`, `.json`, `.jsonl`, `.txt`.

Safety controls enforced in `backend/app/datasets/importer.py` and `backend/app/api/datasets.py`:
- **Bounded upload reads:** `await file.read(max_bytes + 1)` rejects oversized files with HTTP `413` before full buffering.
- **Format validation:** Unsupported extensions are rejected with HTTP `422`.
- **Path-traversal stripping:** `sanitize_dataset_filename()` removes directory separators and unsafe characters.
- **UTF-8 BOM handling:** Files are decoded using `utf-8-sig` (e.g., fixes `\ufeffid` in UNSW-NB15).
- **SHA-256 deduplication:** Canonical JSON hashing deduplicates repeated records inside each dataset.
- **No silent discards:** Parse failures, malformed JSONL lines, and empty CSV rows are counted in `rejected_records` and reported in `import_report.validation_errors`.
- **Untrusted data treatment:** Imported values and labels are stored strictly as passive data fields and never executed or injected into system prompts.
- **CSV Formula Injection Protection (CWE-1236):** `sanitize_csv_cell()` prefixes values starting with `=`, `+`, `-`, `@`, `\t`, or `\r` with `'` on CSV export.

## 3. REST API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/datasets/catalog` | Curated provenance-verified Hugging Face dataset catalog |
| `GET` | `/api/v1/datasets` | Paginated dataset registry with search and origin/verification filters |
| `POST` | `/api/v1/datasets` | Register dataset metadata entry |
| `POST` | `/api/v1/datasets/import` | Multipart upload, validate, normalize, deduplicate, and profile a dataset |
| `GET` | `/api/v1/datasets/{id}` | Full provenance, schema, import/quality reports, and split metadata |
| `DELETE` | `/api/v1/datasets/{id}` | Delete dataset, records, and saved evaluations |
| `GET` | `/api/v1/datasets/{id}/quality` | Recompute quality report (labels, missing core fields, timestamps, numeric summary) |
| `GET` | `/api/v1/datasets/{id}/statistics` | Concise summary stats and split distribution |
| `POST` | `/api/v1/datasets/{id}/split` | Create reproducible train/val/test splits with overlap check |
| `POST` | `/api/v1/datasets/{id}/evaluate` | Run detection-rule evaluation on selected split |
| `GET` | `/api/v1/datasets/{id}/evaluation` | Retrieve saved evaluation history |
| `GET` | `/api/v1/datasets/{id}/ai-examples` | Structured passive-data export interface for future Phases 7–8 |
| `GET` | `/api/v1/datasets/{id}/export` | Safe `json` or `csv` report/sample export |

## 4. Configuration (`.env`)

```dotenv
DATASET_STORAGE_DIR=./data/datasets
DATASET_MAX_UPLOAD_MB=50
DATASET_DEFAULT_SEED=42
```

## 5. Reproducing the Real HF Import & Evaluation

```powershell
backend\.venv\Scripts\python.exe scripts\evaluate_hf_datasets.py
```

Outputs genuine metrics to `docs/phase6_hf_eval_results.json`.
