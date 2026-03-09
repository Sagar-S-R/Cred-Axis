"""
Risk Scoring Engine — core deterministic scoring logic.

Rules:
* No LLM.
* No I/O.
* No DB.
* Pure functional.
* Deterministic output for identical inputs.

Usage:
    from risk_engine.scoring_model import calculate_risk
    result = calculate_risk(features, config)
"""
from __future__ import annotations

from core.config import settings
from risk_engine.feature_config import normalize_feature
from risk_engine.feature_weights import FEATURE_WEIGHTS, validate_weights
from risk_engine.validators import validate_features

# ─── Grade thresholds ─────────────────────────────────────────────────────────

GRADE_LOW_THRESHOLD = 0.30
GRADE_MEDIUM_THRESHOLD = 0.60


def _compute_grade(risk_score: float) -> str:
    if risk_score <= GRADE_LOW_THRESHOLD:
        return "LOW"
    elif risk_score <= GRADE_MEDIUM_THRESHOLD:
        return "MEDIUM"
    else:
        return "HIGH"


def _compute_interest_rate(
    risk_score: float,
    base_rate: float = settings.BASE_INTEREST_RATE,
    multiplier: float = settings.RISK_PREMIUM_MULTIPLIER,
) -> float:
    """interest_rate = BASE_RATE + risk_score * MULTIPLIER."""
    return round(base_rate + risk_score * multiplier, 4)


def _compute_approved_limit(grade: str, requested_limit: float) -> float:
    multipliers = {
        "LOW": settings.LIMIT_MULTIPLIER_LOW,
        "MEDIUM": settings.LIMIT_MULTIPLIER_MEDIUM,
        "HIGH": settings.LIMIT_MULTIPLIER_HIGH,
    }
    return round(requested_limit * multipliers[grade], 2)


# ─── Public API ───────────────────────────────────────────────────────────────

def calculate_risk(
    features: dict[str, float],
    config: dict | None = None,
    requested_limit: float = settings.DEFAULT_REQUESTED_LIMIT,
) -> dict:
    """
    Calculate risk score, grade, interest rate, approved limit, and
    per-feature contributions.

    Args:
        features: Dict of feature_name → raw float value.
        config: Optional override dict with keys:
                  'weights': dict[str, float]  — custom weight map
                  'base_rate': float
                  'limit_multipliers': dict{'LOW','MEDIUM','HIGH': float}
        requested_limit: Loan amount requested (₹).

    Returns:
        {
            "risk_score": float,      # [0, 1]
            "grade": str,             # LOW | MEDIUM | HIGH
            "interest_rate": float,   # %
            "approved_limit": float,  # ₹
            "feature_contributions": dict[str, float],
            "normalized_features": dict[str, float],
        }
    """
    # Apply optional config overrides
    weights = FEATURE_WEIGHTS.copy()
    base_rate = settings.BASE_INTEREST_RATE
    limit_mult_low = settings.LIMIT_MULTIPLIER_LOW
    limit_mult_medium = settings.LIMIT_MULTIPLIER_MEDIUM
    limit_mult_high = settings.LIMIT_MULTIPLIER_HIGH

    if config:
        if "weights" in config:
            weights = config["weights"]
            validate_weights(weights)
        if "base_rate" in config:
            base_rate = float(config["base_rate"])
        if "limit_multipliers" in config:
            lm = config["limit_multipliers"]
            limit_mult_low = lm.get("LOW", limit_mult_low)
            limit_mult_medium = lm.get("MEDIUM", limit_mult_medium)
            limit_mult_high = lm.get("HIGH", limit_mult_high)

    # Validate input
    validate_features(features)

    # Normalize each feature
    normalized: dict[str, float] = {}
    for feature_name, raw_value in features.items():
        if feature_name in weights:
            normalized[feature_name] = normalize_feature(feature_name, raw_value)

    # Weighted sum
    risk_score = sum(
        normalized[f] * weights[f]
        for f in weights
        if f in normalized
    )
    risk_score = round(max(0.0, min(1.0, risk_score)), 6)

    # Grade
    grade = _compute_grade(risk_score)

    # Interest rate
    interest_rate = round(base_rate + risk_score * settings.RISK_PREMIUM_MULTIPLIER, 4)

    # Approved limit
    limit_multipliers = {
        "LOW": limit_mult_low,
        "MEDIUM": limit_mult_medium,
        "HIGH": limit_mult_high,
    }
    approved_limit = round(requested_limit * limit_multipliers[grade], 2)

    # Per-feature contributions
    contributions = {
        f: round(normalized[f] * weights[f], 6)
        for f in weights
        if f in normalized
    }

    return {
        "risk_score": risk_score,
        "grade": grade,
        "interest_rate": interest_rate,
        "approved_limit": approved_limit,
        "feature_contributions": contributions,
        "normalized_features": normalized,
    }
