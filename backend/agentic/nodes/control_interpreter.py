"""
Node 9: control_interpreter_node

Validates and interprets the officer's modification object.
Determines which feature to change and to what value.
No direct state mutation — returns the validated interpretation.
"""
from __future__ import annotations

import json

from agentic.state import CreditAppState
from risk_engine.feature_weights import FEATURE_WEIGHTS
from utils.logger import get_logger

logger = get_logger(__name__)

# Features that officers are allowed to modify
ALLOWED_FEATURES = set(FEATURE_WEIGHTS.keys())


def control_interpreter_node(state: CreditAppState) -> CreditAppState:
    """
    Interpret the modification_object from the officer.
    Either:
    1. Parse a structured {feature, value} pair directly.
    2. Use Groq to interpret free-text officer instruction (supports multiple features).
    """
    logger.info(f"[{state.application_id}] Running control_interpreter_node")

    modification = state.modification_object or {}
    interpretations = _interpret_modification(modification, state.application_id)

    if not interpretations:
        return state.model_copy(update={
            "flags": {
                **state.flags,
                "control_interpretation_error": "Could not interpret modification",
            },
            "requires_human": True,
            "human_reason": "cannot_interpret_control_modification",
            "current_node": "control_interpreter",
            "execution_log": state.execution_log + ["control_interpreter"],
        })

    # Apply ALL interpreted changes to features
    updated_features = dict(state.structured_features)
    for interp in interpretations:
        updated_features[interp["target_feature"]] = interp["new_value"]

    return state.model_copy(update={
        "structured_features": updated_features,
        "flags": {**state.flags, "control_interpretation": interpretations},
        "current_node": "control_interpreter",
        "execution_log": state.execution_log + ["control_interpreter"],
    })


def _interpret_modification(
    modification: dict, application_id: str
) -> list[dict] | None:
    """
    Attempt to interpret the modification. Returns a LIST of {target_feature, new_value}.

    Priority:
    1. Direct structured form: {"target_feature": "...", "new_value": N}
    2. Feature key-value pairs: {"debt_to_equity": 1.5, "capacity_utilization": 0.72}
    3. Free-text via Groq: {"officer_instruction": "reduce D/E to 1.5 and lower ICR to 3.6"}
    """
    # Case 1: Explicit single structured form
    if "target_feature" in modification and "new_value" in modification:
        feat = modification["target_feature"]
        val = float(modification["new_value"])
        if feat in ALLOWED_FEATURES:
            return [{"target_feature": feat, "new_value": val}]

    # Case 2: Direct feature key-value pairs (one or many)
    direct = []
    for feat in ALLOWED_FEATURES:
        if feat in modification:
            direct.append({"target_feature": feat, "new_value": float(modification[feat])})
    if direct:
        return direct

    # Case 3: Free-text instruction via Groq
    instruction = modification.get("officer_instruction", "")
    if instruction:
        return _llm_interpret(instruction, application_id)

    return None


def _llm_interpret(
    instruction: str, application_id: str
) -> list[dict] | None:
    """Use Groq to parse a free-text instruction into a list of {target_feature, new_value}."""
    from utils.llm import call_llm_json

    allowed_list = "\n".join(f"- {f}" for f in sorted(ALLOWED_FEATURES))
    prompt = f"""An officer has given this instruction to modify a credit application's risk features:
"{instruction}"

Identify ALL financial features to change and their new numeric values.

Allowed features (use EXACT names):
{allowed_list}

Feature value guidance:
- interest_coverage_ratio: EBITDA / Interest Expense (e.g. 3.63 means EBITDA=29.8Cr ÷ Interest=8.2Cr)
- capacity_utilization: fraction 0-1 (72% → 0.72)
- debt_to_equity: ratio (e.g. 0.64)
- cash_flow_volatility: normalized 0-1 (0.10=low, 0.25=moderate, 0.5=high)
- promoter_risk_score: 0-1 (lower = safer)
- regulatory_risk_score: 0-1 (lower = safer)
- gst_bank_mismatch_percent: percentage points (e.g. 5.0)
- litigation_count: integer count

Return ONLY valid JSON in this exact format:
{{"changes": [{{"target_feature": "<feature_name>", "new_value": <number>}}, ...]}}

If no clear change is identifiable, return: {{"changes": []}}
"""
    try:
        parsed = call_llm_json(prompt, application_id)
        items = parsed.get("changes", [])
        if not isinstance(items, list):
            return None
        result = []
        for item in items:
            feat = item.get("target_feature")
            val  = item.get("new_value")
            if feat and val is not None and feat in ALLOWED_FEATURES:
                result.append({"target_feature": feat, "new_value": float(val)})
        return result if result else None
    except Exception:
        return None
