# SAFE_WITH_ME — Dataset Methodology

Historical Phase 6 records: [PHASE6_IMPLEMENTATION_REPORT.md](../PHASE6_IMPLEMENTATION_REPORT.md), [HUGGING_FACE_DATASET_RESEARCH.md](../HUGGING_FACE_DATASET_RESEARCH.md), [DATASET_SOURCES_AND_LICENSES.md](../DATASET_SOURCES_AND_LICENSES.md), [DETECTION_EVALUATION_METHODOLOGY.md](../DETECTION_EVALUATION_METHODOLOGY.md).

- **Catalog & Provenance:** 10 curated Hugging Face cybersecurity datasets tracked with publisher, license, verification status, version, SHA-256 hash, and record counts.
- **Label Taxonomy:** Maps raw labels transparently into `benign`, `suspicious`, `malicious`, or `unknown` while preserving original source labels.
- **Leakage Prevention:** Deterministic stratified/temporal splits (`seed=42`) with duplicate protection across splits (UNSW-NB15 `Normal=44.94%` matching full 82,332 rows).
- **Rule Applicability Gating:** Rules unsupported by a dataset's schema are explicitly reported `NOT_APPLICABLE` instead of producing misleading zeros.
- **Notable Raw Host/IDS Results (Phase 6):** `linux_auth` F1 `89.3%`, `suricata` P `100%` / R `50%`, `sysmon` P `100%` / R `40%`, `windows_evtx` P `100%` / R `48.2%`, `wazuh` P `60%` / R `50%`.
