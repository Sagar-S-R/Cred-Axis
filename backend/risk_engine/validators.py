"""
Feature validation layer.

Validates the raw feature dict BEFORE risk scoring runs.
OCR errors or extraction mistakes must be caught here, not silently propagated.
"""
from __future__ import annotations

import math

from risk_engine.feature_weights import FEATURE_WEIGHTS

# Features that must be present (non-None, non-NaN)
REQUIRED_FEATURES = set(FEATURE_WEIGHTS.keys())

# Features that must never be negative
NON_NEGATIVE_FEATURES = {
    "interest_coverage_ratio",
    "litigation_count",
    "gst_bank_mismatch_percent",
    "capacity_utilization",
}

# Allowed min/max bounds for each feature
FEATURE_BOUNDS: dict[str, tuple[float, float]] = {
    "debt_to_equity": (0.0, 50.0),
    "interest_coverage_ratio": (-100.0, 100.0),  # can be negative in distress
    "litigation_count": (0.0, 10_000.0),
    "gst_bank_mismatch_percent": (0.0, 100.0),
    "capacity_utilization": (0.0, 1.0),
    "promoter_risk_score": (0.0, 1.0),
    "regulatory_risk_score": (0.0, 1.0),
    "cash_flow_volatility": (0.0, 5.0),  # CV can exceed 1 in extreme cases
}


def validate_features(features: dict[str, float]) -> None:
    """
    Validate that features dict is complete and well-formed.

    Raises:
        ValueError: with a descriptive message on the first failure.
    """
    missing = REQUIRED_FEATURES - set(features.keys())
    if missing:
        raise ValueError(
            f"Missing required features: {sorted(missing)}. "
            f"Risk scoring cannot proceed with incomplete data."
        )

    for name, value in features.items():
        if name not in REQUIRED_FEATURES:
            continue  # allow extra features; only validate required ones

        if value is None:
            raise ValueError(f"Feature '{name}' is None. All features must be numeric.")

        if isinstance(value, float) and math.isnan(value):
            raise ValueError(
                f"Feature '{name}' is NaN. OCR/extraction may have failed."
            )

        if isinstance(value, float) and math.isinf(value):
            raise ValueError(f"Feature '{name}' is Inf. Check raw calculation.")

        if name in NON_NEGATIVE_FEATURES and value < 0:
            raise ValueError(
                f"Feature '{name}' is negative ({value}). "
                f"This feature must be non-negative."
            )

        if name in FEATURE_BOUNDS:
            lo, hi = FEATURE_BOUNDS[name]
            if not (lo <= value <= hi):
                raise ValueError(
                    f"Feature '{name}' value {value} is outside expected range "
                    f"[{lo}, {hi}]. Possible extraction error."
                )
