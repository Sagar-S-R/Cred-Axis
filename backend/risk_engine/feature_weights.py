"""
Feature weight configuration.

All weights must sum to exactly 1.0.
A validation check is run at import time.
"""

FEATURE_WEIGHTS: dict[str, float] = {
    "debt_to_equity": 0.15,
    "interest_coverage_ratio": 0.15,
    "litigation_count": 0.10,
    "gst_bank_mismatch_percent": 0.15,
    "capacity_utilization": 0.10,
    "promoter_risk_score": 0.10,
    "regulatory_risk_score": 0.10,
    "cash_flow_volatility": 0.15,
}


def validate_weights(weights: dict[str, float]) -> None:
    """Raise ValueError if weights do not sum to 1.0 (within tolerance)."""
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(
            f"Feature weights must sum to 1.0. Current sum: {total:.6f}"
        )


# Validate at import time — fails fast if weights are misconfigured.
validate_weights(FEATURE_WEIGHTS)
