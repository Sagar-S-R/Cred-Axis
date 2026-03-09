"""
Explainability module for the CredAxis risk engine.

Produces human-readable explanations of risk scores, grade drivers,
and per-feature contributions.
"""
from __future__ import annotations

from risk_engine.scoring_model import calculate_risk


def explain_risk(
    features: dict[str, float],
    requested_limit: float,
    config: dict | None = None,
) -> dict:
    """
    Return a full explainability payload for a feature vector.

    Returns:
        {
            "risk_score": float,
            "grade": str,
            "interest_rate": float,
            "approved_limit": float,
            "feature_contributions": dict,
            "normalized_features": dict,
            "top_risk_drivers": list[dict],   # sorted by contribution desc
            "grade_justification": str,
        }
    """
    result = calculate_risk(features, config=config, requested_limit=requested_limit)

    # Sort features by contribution (highest = biggest risk driver)
    sorted_drivers = sorted(
        [
            {"feature": k, "contribution": v, "normalized_value": result["normalized_features"].get(k)}
            for k, v in result["feature_contributions"].items()
        ],
        key=lambda x: x["contribution"],
        reverse=True,
    )

    top_3 = sorted_drivers[:3]
    top_3_names = [d["feature"] for d in top_3]

    justification = (
        f"Grade is {result['grade']} (risk score = {result['risk_score']:.4f}). "
        f"Primary risk drivers: {', '.join(top_3_names)}."
    )

    return {
        **result,
        "top_risk_drivers": sorted_drivers,
        "grade_justification": justification,
    }
