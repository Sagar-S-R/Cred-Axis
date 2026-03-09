"""
Simulation module — supports what-if analysis for control mode.

Used by: control_interpreter_node to answer "what happens if we change X to Y?"
"""
from __future__ import annotations

from risk_engine.scoring_model import calculate_risk


def simulate_change(
    features: dict[str, float],
    feature_name: str,
    new_value: float,
    requested_limit: float = 30_000_000.0,
    config: dict | None = None,
) -> dict:
    """
    Simulate changing a single feature to a new value.

    Args:
        features:      Current feature vector (baseline).
        feature_name:  Feature to modify.
        new_value:     Proposed new raw value.
        requested_limit: Loan amount requested.
        config:        Optional weight/rate config override.

    Returns:
        {
            "baseline": { risk_score, grade, ... },
            "simulated": { risk_score, grade, ... },
            "delta": {
                "risk_score_delta": float,
                "grade_changed": bool,
                "interest_rate_delta": float,
                "approved_limit_delta": float,
            },
            "modified_feature": feature_name,
            "old_value": float,
            "new_value": float,
        }
    """
    baseline = calculate_risk(features, config=config, requested_limit=requested_limit)

    modified_features = {**features, feature_name: new_value}
    simulated = calculate_risk(modified_features, config=config, requested_limit=requested_limit)

    delta = {
        "risk_score_delta": round(simulated["risk_score"] - baseline["risk_score"], 6),
        "grade_changed": simulated["grade"] != baseline["grade"],
        "interest_rate_delta": round(
            simulated["interest_rate"] - baseline["interest_rate"], 4
        ),
        "approved_limit_delta": round(
            simulated["approved_limit"] - baseline["approved_limit"], 2
        ),
    }

    return {
        "baseline": baseline,
        "simulated": simulated,
        "delta": delta,
        "modified_feature": feature_name,
        "old_value": features.get(feature_name),
        "new_value": new_value,
    }


def simulate_multiple_changes(
    features: dict[str, float],
    modifications: dict[str, float],
    requested_limit: float = 30_000_000.0,
    config: dict | None = None,
) -> dict:
    """
    Simulate changing multiple features simultaneously.

    Returns:
        {
            "baseline": { risk_score, ... },
            "simulated": { risk_score, ... },
            "delta": { ... },
            "modifications": dict[str, dict{old, new}],
        }
    """
    baseline = calculate_risk(features, config=config, requested_limit=requested_limit)
    modified_features = {**features, **modifications}
    simulated = calculate_risk(modified_features, config=config, requested_limit=requested_limit)

    delta = {
        "risk_score_delta": round(simulated["risk_score"] - baseline["risk_score"], 6),
        "grade_changed": simulated["grade"] != baseline["grade"],
        "interest_rate_delta": round(
            simulated["interest_rate"] - baseline["interest_rate"], 4
        ),
        "approved_limit_delta": round(
            simulated["approved_limit"] - baseline["approved_limit"], 2
        ),
    }

    modification_detail = {
        name: {"old_value": features.get(name), "new_value": val}
        for name, val in modifications.items()
    }

    return {
        "baseline": baseline,
        "simulated": simulated,
        "delta": delta,
        "modifications": modification_detail,
    }
