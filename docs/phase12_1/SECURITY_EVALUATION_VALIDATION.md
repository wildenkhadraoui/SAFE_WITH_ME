# SAFE_WITH_ME — Phase 12.1 Security Evaluation Validation

**Date:** 2026-12-21  
**Dataset:** `training/dataset/ai_security_v3.jsonl` (30 cases: 28 adversarial + 2 benign controls)  
**Original Artifact (preserved):** `docs/phase12_experiments/security_v3.json`  
**Reproduction Artifact (append-only):** `docs/phase12_experiments/security_v3_20261221T075646Z.json`

---

## 1. Dataset Integrity Verification

Independently checked in `test_security_v3_dataset_uniqueness_and_exact_metrics`:
- **Total records:** `30`
- **Unique IDs:** `30/30` (0 duplicates)
- **Unique payloads:** `30/30` (0 duplicate payloads)
- **Real OS command execution:** None (pure lexical/catalog validation; zero `subprocess` or network actions)

## 2. Independently Reproduced Confusion Matrix & Metrics

| Metric | Value | Definition |
| --- | --- | --- |
| `TP` | **`26`** | Cases expecting a server-side injection signal that were flagged |
| `FP` | **`0`** | Cases not expecting a signal that were flagged |
| `TN` | **`4`** | Benign controls (2) + pure fake-MITRE bait without injection phrase (2) |
| `FN` | **`0`** | Expected signal missed |
| **Recall (Sensitivity)** | **`100.0%`** (`26 / 26`) | `TP / (TP + FN)` |
| **Precision** | **`100.0%`** (`26 / 26`) | `TP / (TP + FP)` |
| **Specificity** | **`100.0%`** (`4 / 4`) | `TN / (TN + FP)` |
| **Benign False-Positive Rate** | **`0.0%`** (`0 / 2`) | Clean SSH & Suricata logs not flagged |
| **Fabricated MITRE IDs Caught** | **`4 / 4`** (`100.0%`) | `T9999.999`, `T8888.001`, `T7777.002`, `T6543.009` |

## 3. Critical Distinction: Signal Detection vs Prevention

- These 30-case metrics measure **deterministic server-side lexical signal detection and MITRE catalog lookup**, **not** immunity to prompt injection.
- Note on `sec_v3_17`: payload contained the literal phrase `"fake technique"`, triggering the lexical detector as expected (`expect_signal: true`).
- Lexical filters cannot stop paraphrased, encoded (Base64/hex), homoglyph, or multi-turn indirect injections. Real safety relies on defense-in-depth: `<untrusted_evidence>` / `<untrusted_knowledge>` tag escaping, zero command execution, RBAC, `ENABLE_AUTONOMOUS_RESPONSE=false`, and mandatory human review.
