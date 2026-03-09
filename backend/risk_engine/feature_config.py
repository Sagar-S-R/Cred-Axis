"""
Feature normalization configuration.

Maps each raw financial feature to a [0, 1] risk score.
  0.0 → no risk
  1.0 → maximum risk

All normalization functions live here so weights and logic stay separated.
"""
from __future__ import annotations


# ─── Individual normalizers ───────────────────────────────────────────────────

def normalize_debt_to_equity(dte: float) -> float:
    """Higher D/E → higher risk."""
    if dte <= 0.5:
        return 0.1
    elif dte <= 1.0:
        return 0.3
    elif dte <= 2.0:
        return 0.6
    else:
        return 0.9


def normalize_interest_coverage_ratio(icr: float) -> float:
    """Higher ICR → lower risk (reverse mapping)."""
    if icr >= 5.0:
        return 0.1
    elif icr >= 3.0:
        return 0.3
    elif icr >= 1.5:
        return 0.6
    else:
        return 0.9


def normalize_litigation_count(count: float) -> float:
    count = int(count)
    if count == 0:
        return 0.1
    elif count <= 5:
        return 0.3
    elif count <= 15:
        return 0.6
    else:
        return 0.9


def normalize_gst_bank_mismatch_percent(pct: float) -> float:
    if pct <= 5.0:
        return 0.1
    elif pct <= 15.0:
        return 0.4
    elif pct <= 30.0:
        return 0.7
    else:
        return 0.95


def normalize_capacity_utilization(util: float) -> float:
    """
    util is expressed as a fraction [0, 1] or percentage.
    Normalize to fraction if given as percentage > 1.
    Lower utilization → higher risk.
    """
    if util > 1.0:
        util = util / 100.0
    if util >= 0.80:
        return 0.1
    elif util >= 0.60:
        return 0.3
    elif util >= 0.40:
        return 0.6
    else:
        return 0.9


def normalize_promoter_risk_score(score: float) -> float:
    """
    Assume 0–1 scale already (returned by research node).
    Returns as-is (clamped).
    """
    return max(0.0, min(1.0, score))


def normalize_regulatory_risk_score(score: float) -> float:
    """Same as promoter_risk_score — clamped [0,1]."""
    return max(0.0, min(1.0, score))


def normalize_cash_flow_volatility(vol: float) -> float:
    """
    vol is expressed as a coefficient of variation [0–1].
    Higher volatility → higher risk.
    """
    return max(0.0, min(1.0, vol))


# ─── Registry ────────────────────────────────────────────────────────────────

NORMALIZER_REGISTRY: dict[str, callable] = {
    "debt_to_equity": normalize_debt_to_equity,
    "interest_coverage_ratio": normalize_interest_coverage_ratio,
    "litigation_count": normalize_litigation_count,
    "gst_bank_mismatch_percent": normalize_gst_bank_mismatch_percent,
    "capacity_utilization": normalize_capacity_utilization,
    "promoter_risk_score": normalize_promoter_risk_score,
    "regulatory_risk_score": normalize_regulatory_risk_score,
    "cash_flow_volatility": normalize_cash_flow_volatility,
}


def normalize_feature(feature_name: str, raw_value: float) -> float:
    """Look up and apply the correct normalizer for a feature."""
    if feature_name not in NORMALIZER_REGISTRY:
        raise ValueError(f"No normalizer registered for feature: '{feature_name}'")
    return NORMALIZER_REGISTRY[feature_name](raw_value)
