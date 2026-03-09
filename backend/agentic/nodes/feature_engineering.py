"""
Node 6: feature_engineering_node

Merges all data sources into the final numeric feature vector.
Validates completeness before passing to risk engine.
"""
from __future__ import annotations

from agentic.state import CreditAppState
from risk_engine.validators import validate_features
from utils.logger import get_logger

logger = get_logger(__name__)

# Features required by the risk engine
REQUIRED_FEATURES = {
    "debt_to_equity",
    "interest_coverage_ratio",
    "litigation_count",
    "gst_bank_mismatch_percent",
    "capacity_utilization",
    "promoter_risk_score",
    "regulatory_risk_score",
    "cash_flow_volatility",
}


def feature_engineering_node(state: CreditAppState) -> CreditAppState:
    """
    Merge extracted_data, structured_features, external_intel, and
    qualitative_signals into a single validated feature vector.
    """
    logger.info(f"[{state.application_id}] Running feature_engineering_node")

    # Build merged feature dict
    merged: dict[str, float] = {}

    # 1. Structured features (ratios computed by validation_node)
    for k, v in state.structured_features.items():
        if isinstance(v, (int, float)):
            merged[k] = float(v)

    # 2. External intel overlays
    for k, v in state.external_intel.items():
        if isinstance(v, (int, float)):
            merged[k] = float(v)

    # 3. Qualitative adjustment (influence on promoter score)
    qual_adj = state.qualitative_signals.get("qualitative_adjustment", 0.0)
    if "promoter_risk_score" in merged:
        adjusted = merged["promoter_risk_score"] + qual_adj * 0.1
        merged["promoter_risk_score"] = max(0.0, min(1.0, adjusted))

    # 4. Validate required features are present
    missing = REQUIRED_FEATURES - set(merged.keys())
    if missing:
        logger.warning(
            f"[{state.application_id}] Missing features: {missing} — applying defaults"
        )
        defaults = {
            "debt_to_equity": 1.5,
            "interest_coverage_ratio": 2.0,
            "litigation_count": 0.0,
            "gst_bank_mismatch_percent": 10.0,
            "capacity_utilization": 0.6,
            "promoter_risk_score": 0.4,
            "regulatory_risk_score": 0.3,
            "cash_flow_volatility": 0.3,
        }
        for feat in missing:
            merged[feat] = defaults.get(feat, 0.5)

    # 5. Final validation (raises on fatal issues)
    try:
        validate_features(merged)
    except ValueError as exc:
        logger.error(f"[{state.application_id}] Feature validation failed: {exc}")
        return state.model_copy(update={
            "flags": {**state.flags, "feature_validation_error": str(exc)},
            "requires_human": True,
            "human_reason": "feature_validation_failed",
            "current_node": "feature_engineering",
            "execution_log": state.execution_log + ["feature_engineering"],
        })

    return state.model_copy(update={
        "structured_features": merged,
        "current_node": "feature_engineering",
        "execution_log": state.execution_log + ["feature_engineering"],
    })
