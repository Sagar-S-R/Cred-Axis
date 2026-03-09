"""
Risk engine unit tests.

Run with: pytest backend/risk_engine/tests/
"""
import pytest

from risk_engine.feature_weights import FEATURE_WEIGHTS, validate_weights
from risk_engine.scoring_model import calculate_risk
from risk_engine.simulation import simulate_change
from risk_engine.validators import validate_features

# ─── Canonical feature vectors ────────────────────────────────────────────────

LOW_RISK_FEATURES = {
    "debt_to_equity": 0.4,
    "interest_coverage_ratio": 6.0,
    "litigation_count": 0,
    "gst_bank_mismatch_percent": 2.0,
    "capacity_utilization": 0.90,
    "promoter_risk_score": 0.1,
    "regulatory_risk_score": 0.1,
    "cash_flow_volatility": 0.1,
}

HIGH_RISK_FEATURES = {
    "debt_to_equity": 3.5,
    "interest_coverage_ratio": 1.0,
    "litigation_count": 20,
    "gst_bank_mismatch_percent": 35.0,
    "capacity_utilization": 0.30,
    "promoter_risk_score": 0.9,
    "regulatory_risk_score": 0.8,
    "cash_flow_volatility": 0.8,
}

HIGH_LITIGATION_FEATURES = {**LOW_RISK_FEATURES, "litigation_count": 25}
HIGH_MISMATCH_FEATURES = {**LOW_RISK_FEATURES, "gst_bank_mismatch_percent": 40.0}


# ─── Weight validation ────────────────────────────────────────────────────────

def test_weight_sum_equals_one():
    """Weights must sum to exactly 1.0."""
    total = sum(FEATURE_WEIGHTS.values())
    assert abs(total - 1.0) < 1e-6


def test_invalid_weights_raise():
    bad_weights = {**FEATURE_WEIGHTS, "debt_to_equity": 0.99}  # sum >> 1
    with pytest.raises(ValueError, match="sum to 1.0"):
        validate_weights(bad_weights)


# ─── Low risk scenario ────────────────────────────────────────────────────────

def test_low_risk_scenario():
    result = calculate_risk(LOW_RISK_FEATURES, requested_limit=10_000_000)
    assert result["grade"] == "LOW"
    assert result["risk_score"] <= 0.30
    assert result["interest_rate"] < 12.0
    assert result["approved_limit"] == pytest.approx(10_000_000, rel=0.01)


# ─── High risk scenario ───────────────────────────────────────────────────────

def test_high_risk_scenario():
    result = calculate_risk(HIGH_RISK_FEATURES, requested_limit=10_000_000)
    assert result["grade"] == "HIGH"
    assert result["risk_score"] > 0.60
    assert result["approved_limit"] == pytest.approx(5_000_000, rel=0.01)


# ─── High litigation ─────────────────────────────────────────────────────────

def test_high_litigation_increases_score():
    base = calculate_risk(LOW_RISK_FEATURES)
    high_lit = calculate_risk(HIGH_LITIGATION_FEATURES)
    assert high_lit["risk_score"] > base["risk_score"]
    assert high_lit["feature_contributions"]["litigation_count"] > 0.05


# ─── High mismatch ───────────────────────────────────────────────────────────

def test_high_mismatch_increases_score():
    base = calculate_risk(LOW_RISK_FEATURES)
    high_mm = calculate_risk(HIGH_MISMATCH_FEATURES)
    assert high_mm["risk_score"] > base["risk_score"]


# ─── Control-mode recalculation ──────────────────────────────────────────────

def test_control_mode_recalculation():
    """Simulate lowering debt_to_equity should reduce risk score."""
    result = simulate_change(
        HIGH_RISK_FEATURES,
        feature_name="debt_to_equity",
        new_value=0.4,
        requested_limit=10_000_000,
    )
    assert result["delta"]["risk_score_delta"] < 0  # score decreased
    assert result["simulated"]["risk_score"] < result["baseline"]["risk_score"]


# ─── Feature validation ───────────────────────────────────────────────────────

def test_missing_feature_raises():
    incomplete = {**LOW_RISK_FEATURES}
    del incomplete["debt_to_equity"]
    with pytest.raises(ValueError, match="Missing required features"):
        validate_features(incomplete)


def test_nan_feature_raises():
    import math
    bad = {**LOW_RISK_FEATURES, "debt_to_equity": math.nan}
    with pytest.raises(ValueError, match="NaN"):
        validate_features(bad)


def test_negative_non_negative_feature_raises():
    bad = {**LOW_RISK_FEATURES, "litigation_count": -1}
    with pytest.raises(ValueError, match="negative"):
        validate_features(bad)


def test_out_of_range_feature_raises():
    bad = {**LOW_RISK_FEATURES, "promoter_risk_score": 2.5}
    with pytest.raises(ValueError, match="outside expected range"):
        validate_features(bad)


# ─── Determinism ─────────────────────────────────────────────────────────────

def test_deterministic_output():
    """Same input must always produce identical output."""
    r1 = calculate_risk(LOW_RISK_FEATURES)
    r2 = calculate_risk(LOW_RISK_FEATURES)
    assert r1 == r2


# ─── Output structure ─────────────────────────────────────────────────────────

def test_output_structure():
    result = calculate_risk(LOW_RISK_FEATURES)
    assert "risk_score" in result
    assert "grade" in result
    assert "interest_rate" in result
    assert "approved_limit" in result
    assert "feature_contributions" in result
    assert "normalized_features" in result
    assert result["grade"] in ("LOW", "MEDIUM", "HIGH")
    assert 0.0 <= result["risk_score"] <= 1.0
