"""
Node 7: risk_engine_node

Pure deterministic risk scoring. NO LLM.
Imports from risk_engine — the only coupling.
"""
from __future__ import annotations

from agentic.state import CreditAppState
from risk_engine.scoring_model import calculate_risk
from utils.logger import get_logger

logger = get_logger(__name__)


def risk_engine_node(state: CreditAppState) -> CreditAppState:
    """
    Run the deterministic risk scoring engine on the feature vector.
    Stores result in state.risk_output.
    """
    logger.info(f"[{state.application_id}] Running risk_engine_node")

    features = state.structured_features

    # Log full feature snapshot before scoring (audit trail)
    logger.info(
        f"[{state.application_id}] Risk engine input features: {features}"
    )

    try:
        result = calculate_risk(features)
        logger.info(
            f"[{state.application_id}] Risk result: "
            f"score={result['risk_score']:.4f} grade={result['grade']} "
            f"rate={result['interest_rate']:.2f}%"
        )

        return state.model_copy(update={
            "risk_output": result,
            "current_node": "risk_engine",
            "execution_log": state.execution_log + ["risk_engine"],
        })

    except Exception as exc:
        logger.exception(f"[{state.application_id}] Risk engine FAILED: {exc}")
        # Risk engine failure is non-recoverable — re-raise
        raise RuntimeError(f"Risk engine failed: {exc}") from exc
