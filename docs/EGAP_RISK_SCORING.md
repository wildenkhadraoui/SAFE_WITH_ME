# SAFE_WITH_ME — Explainable Risk Scoring Model (EGAP)

**Status:** Phase 3 Implemented (Experimental Initial Weights)

## 1. Formula

\[
R = \text{clamp}_{[0,100]}\!\left(0.30 S + 0.25 C + 0.20 T + 0.15 A + 0.10 F + B_{\text{rep}}\right)
\]

| Symbol | Component | Default Weight | Normalization (0–100) |
|---|---|---|---|
| `S` | Severity | `0.30` | Alert/event severity (`info=10`, `low=25`, `medium=50`, `high=75`, `critical=95`) or max event score |
| `C` | Correlation Strength | `0.25` | Single isolated alert = `15+`; grows with correlated alert count & shared indicators |
| `T` | Threat Intelligence Relevance | `0.20` | `0` when no IOC match (never fabricated); `40 + hits*10 + max_conf*20` when matched |
| `A` | Asset Criticality | `0.15` | Configured asset score (`0–100`); defaults to `50` and flags `asset_criticality_defaulted: true` |
| `F` | Evidence Confidence | `0.10` | Rule/alert confidence scaled to `0–100` |
| `B_rep` | Repetition Adjustment | additive (max `+10`) | `min(max(event_count - 1, 0), 20) * 0.5` |

## 2. Risk Tiers

| Score Range | Tier |
|---|---|
| `85 – 100` | `critical` |
| `65 – 84.99` | `high` |
| `40 – 64.99` | `medium` |
| `0 – 39.99` | `low` |

## 3. Limitations & Scientific Integrity

- Weights (`0.30, 0.25, 0.20, 0.15, 0.10`) are **initial experimental parameters**, not empirically calibrated coefficients.
- Missing asset criticality defaults to `50.0` explicitly via `asset_criticality_defaulted: true`.
- Missing threat intelligence always contributes `0.0`; external reputation scores are never fabricated.
- Every scored alert and correlated incident stores its full `risk_breakdown` JSON for auditability.
