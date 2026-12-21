"""Explainable 0–100 risk-scoring model (EGAP experimental weights)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

# Initial experimental weights — sum to 1.00. Configurable at runtime.
DEFAULT_WEIGHTS: dict[str, float] = {
    "severity": 0.30,
    "correlation": 0.25,
    "threat_intel": 0.20,
    "asset_criticality": 0.15,
    "evidence_confidence": 0.10,
}

SEVERITY_BASE_SCORE: dict[str, float] = {
    "info": 10.0,
    "low": 25.0,
    "medium": 50.0,
    "high": 75.0,
    "critical": 95.0,
}


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, float(value)))


@dataclass(frozen=True)
class RiskFactors:
    severity_score: float
    correlation_score: float
    threat_intel_score: float
    asset_criticality_score: float
    evidence_confidence_score: float
    repetition_bonus: float = 0.0


def validate_weights(weights: dict[str, float] | None) -> dict[str, float]:
    """Validate and normalize risk scoring weights."""
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    merged = {k: max(0.0, float(weights.get(k, DEFAULT_WEIGHTS[k]))) for k in DEFAULT_WEIGHTS}
    total = sum(merged.values())
    if total <= 0.0:
        raise ValueError("Risk weights must sum to a positive value.")
    return {k: v / total for k, v in merged.items()}


def compute_risk_score(
    *,
    severity: str,
    severity_score: int | float | None = None,
    event_count: int = 1,
    confidence: float = 0.7,
    correlated_alert_count: int = 1,
    shared_indicator_count: int = 0,
    threat_intel_hits: int = 0,
    threat_intel_max_confidence: float = 0.0,
    asset_criticality: float | None = None,
    weights: dict[str, float] | None = None,
) -> tuple[float, dict[str, Any]]:
    """
    Compute an explainable 0–100 risk score using weighted factors:
        R = 0.30*S + 0.25*C + 0.20*T + 0.15*A + 0.10*F + repetition_adjustment (clamped 0..100)

    All component inputs are normalized to [0, 100]. Missing asset_criticality
    defaults to 50.0 (medium baseline) and is explicitly flagged as defaulted.
    """
    w = validate_weights(weights)

    sev_raw = (
        float(severity_score)
        if severity_score is not None and severity_score > 0
        else SEVERITY_BASE_SCORE.get(severity.strip().lower(), 10.0)
    )
    sev_norm = _clamp(sev_raw)

    # Correlation strength grows with number of distinct correlated alerts & shared indicators.
    if correlated_alert_count <= 1 and shared_indicator_count == 0:
        corr_norm = 15.0 if event_count == 1 else _clamp(15.0 + min(event_count - 1, 10) * 3.0)
    else:
        corr_norm = _clamp(
            25.0
            + min(max(correlated_alert_count - 1, 0), 5) * 12.0
            + min(shared_indicator_count, 5) * 6.0
        )

    # Threat intelligence relevance is 0 if no IOC matches (never fabricated).
    if threat_intel_hits > 0:
        ti_norm = _clamp(40.0 + min(threat_intel_hits, 4) * 10.0 + _clamp(threat_intel_max_confidence, 0.0, 1.0) * 20.0)
    else:
        ti_norm = 0.0

    asset_defaulted = asset_criticality is None
    asset_norm = 50.0 if asset_defaulted else _clamp(asset_criticality)

    conf_norm = _clamp(confidence * 100.0 if confidence <= 1.0 else confidence)

    # Bounded repetition bonus (up to +10 pts) for repeated matching events.
    repetition_bonus = round(min(max(event_count - 1, 0), 20) * 0.5, 2)

    contributions = {
        "severity": round(w["severity"] * sev_norm, 2),
        "correlation": round(w["correlation"] * corr_norm, 2),
        "threat_intel": round(w["threat_intel"] * ti_norm, 2),
        "asset_criticality": round(w["asset_criticality"] * asset_norm, 2),
        "evidence_confidence": round(w["evidence_confidence"] * conf_norm, 2),
    }

    weighted_total = sum(contributions.values()) + repetition_bonus
    final_score = round(_clamp(weighted_total), 2)

    if final_score >= 85:
        tier = "critical"
    elif final_score >= 65:
        tier = "high"
    elif final_score >= 40:
        tier = "medium"
    else:
        tier = "low"

    factors = RiskFactors(
        severity_score=round(sev_norm, 2),
        correlation_score=round(corr_norm, 2),
        threat_intel_score=round(ti_norm, 2),
        asset_criticality_score=round(asset_norm, 2),
        evidence_confidence_score=round(conf_norm, 2),
        repetition_bonus=repetition_bonus,
    )

    breakdown: dict[str, Any] = {
        "formula": "R = wS*S + wC*C + wT*T + wA*A + wF*F + repetition_bonus (clamped 0-100)",
        "weights": {k: round(v, 4) for k, v in w.items()},
        "factors": asdict(factors),
        "contributions": contributions,
        "repetition_bonus": repetition_bonus,
        "asset_criticality_defaulted": asset_defaulted,
        "threat_intel_hits": threat_intel_hits,
        "final_score": final_score,
        "risk_tier": tier,
        "experimental_notice": (
            "Initial experimental weights; not yet empirically calibrated on labeled production incidents."
        ),
    }
    return final_score, breakdown
