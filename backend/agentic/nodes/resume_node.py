"""
Node 10: resume_node

Handles HITL resume — injects human corrections into the interrupted state
and continues graph execution from the interrupted node.
"""
from __future__ import annotations

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)


def resume_node(state: CreditAppState) -> CreditAppState:
    """
    Inject the human correction payload into state and clear interrupts.
    The graph will continue normally from the next node after resume.
    """
    logger.info(f"[{state.application_id}] Running resume_node (HITL)")

    correction = state.modification_object or {}

    # Apply any feature corrections from the human
    updated_features = {**state.structured_features}
    updated_extracted = {**state.extracted_data}

    for key, value in correction.items():
        if key.startswith("feature:"):
            # Format: "feature:debt_to_equity" → update structured feature
            feature_name = key.split(":", 1)[1]
            updated_features[feature_name] = float(value)
        elif key.startswith("extracted:"):
            # Format: "extracted:revenue" → update extracted data
            field_name = key.split(":", 1)[1]
            updated_extracted[field_name] = value
        elif key in ("officer_instruction", "reason"):
            # Handled by qualitative node
            pass
        else:
            # Assume it's a direct feature correction
            try:
                updated_features[key] = float(value)
            except (ValueError, TypeError):
                updated_extracted[key] = value

    logger.info(
        f"[{state.application_id}] HITL correction applied. "
        f"Modified features: {set(correction.keys())}"
    )

    return state.model_copy(update={
        "structured_features": updated_features,
        "extracted_data": updated_extracted,
        "requires_human": False,
        "human_reason": None,
        "flags": {
            **state.flags,
            "hitl_correction_applied": True,
            "hitl_correction_keys": list(correction.keys()),
        },
        "current_node": "resume",
        "execution_log": state.execution_log + ["resume"],
    })
