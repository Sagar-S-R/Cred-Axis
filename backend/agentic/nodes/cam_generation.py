"""
Node 8: cam_generation_node

Generates a structured CAM (Credit Appraisal Memo) summary via Gemini.
Uses state.risk_output + structured_features ONLY. No hallucination.
"""
from __future__ import annotations

import json

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)


def cam_generation_node(state: CreditAppState) -> CreditAppState:
    """
    Generate a structured CAM summary document.
    Falls back to a template-based CAM if Gemini is unavailable.
    """
    logger.info(f"[{state.application_id}] Running cam_generation_node")

    cam = _generate_cam(state)

    return state.model_copy(update={
        "cam_summary": cam,
        "current_node": "cam_generation",
        "execution_log": state.execution_log + ["cam_generation"],
    })


def _generate_cam(state: CreditAppState, attempt: int = 0) -> dict:
    """Call Groq to produce a structured CAM. Falls back to template on failure."""
    from utils.llm import call_llm_json

    risk = state.risk_output
    features = state.structured_features
    company = state.extracted_data.get("company_name", "Unknown Company")

    prompt = f"""Generate a structured Credit Appraisal Memo (CAM) summary for a corporate loan application.

Company: {company}
Risk Score: {risk.get('risk_score', 'N/A')}
Risk Grade: {risk.get('grade', 'N/A')}
Interest Rate: {risk.get('interest_rate', 'N/A')}%
Approved Limit: ₹{risk.get('approved_limit', 'N/A')}

Key Financial Features:
{json.dumps(features, indent=2)}

Return ONLY valid JSON with these fields:
{{
  "executive_summary": "string (2-3 sentences)",
  "credit_strengths": ["list", "of", "strengths"],
  "credit_risks": ["list", "of", "risks"],
  "recommendation": "APPROVE | APPROVE_WITH_CONDITIONS | REJECT",
  "key_covenants": ["list", "of", "proposed", "covenants"],
  "monitoring_triggers": ["list", "of", "early", "warning", "indicators"]
}}

Base everything exclusively on the provided data. Do not hallucinate.
"""
    try:
        return call_llm_json(prompt, state.application_id)
    except Exception:
        return _template_cam(state)


def _template_cam(state: CreditAppState) -> dict:
    """Template-based CAM when Gemini is unavailable."""
    risk = state.risk_output
    grade = risk.get("grade", "MEDIUM")

    return {
        "executive_summary": (
            f"The borrower presents a {grade} risk profile with a risk score of "
            f"{risk.get('risk_score', 0):.4f}. "
            f"Recommended interest rate: {risk.get('interest_rate', 0):.2f}%. "
            f"Approved limit: ₹{risk.get('approved_limit', 0):,.0f}."
        ),
        "credit_strengths": _derive_strengths(state),
        "credit_risks": _derive_risks(state),
        "recommendation": _map_grade_to_recommendation(grade),
        "key_covenants": [
            "Maintain D/E ratio below 2.5x",
            "Maintain ICR above 1.5x",
            "Quarterly financial reporting",
        ],
        "monitoring_triggers": [
            "ICR falls below 1.2x",
            "GST mismatch exceeds 20%",
            "Revenue decline > 15% YoY",
        ],
    }


def _derive_strengths(state: CreditAppState) -> list[str]:
    f = state.structured_features
    strengths = []
    if f.get("interest_coverage_ratio", 0) > 3:
        strengths.append("Strong interest coverage ratio")
    if f.get("capacity_utilization", 0) > 0.7:
        strengths.append("High capacity utilization")
    if f.get("debt_to_equity", 99) < 1.5:
        strengths.append("Conservative leverage profile")
    return strengths or ["Adequate financial profile"]


def _derive_risks(state: CreditAppState) -> list[str]:
    f = state.structured_features
    risks = []
    if f.get("gst_bank_mismatch_percent", 0) > 15:
        risks.append("Elevated GST to bank statement mismatch")
    if f.get("litigation_count", 0) > 5:
        risks.append("Active litigation exposure")
    if f.get("promoter_risk_score", 0) > 0.5:
        risks.append("Elevated promoter risk score")
    return risks or ["Standard credit risks applicable"]


def _map_grade_to_recommendation(grade: str) -> str:
    if grade == "LOW":
        return "APPROVE"
    elif grade == "MEDIUM":
        return "APPROVE_WITH_CONDITIONS"
    else:
        return "REJECT"
