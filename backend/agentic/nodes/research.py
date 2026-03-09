"""
Node 4: research_node

External intelligence gathering via the Tavily + Groq web search sub-agent.
The sub-agent runs a LangGraph ReAct loop: search → observe → reason → synthesize.

Input:  company_name, pan_number (optional)
Output: structured intel dict → promoter_risk_score, regulatory_risk_score,
        negative_news_flag, litigation_count, gst_bank_mismatch_percent, etc.
"""
from __future__ import annotations

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)


def research_node(state: CreditAppState) -> CreditAppState:
    """
    Gather real-time external intelligence on the company using the
    Tavily web search sub-agent (LangGraph ReAct + Groq).
    Falls back to Groq training-data knowledge if Tavily is unavailable.
    """
    logger.info(f"[{state.application_id}] Running research_node")

    company_name = state.extracted_data.get("company_name", "Unknown Company")
    pan_number = state.extracted_data.get("pan_number")  # optional

    from agentic.orchestrator_agent import run_orchestrator
    intel = run_orchestrator(
        company_name=company_name,
        financial_profile=state.extracted_data,   # full financials → LLM reasons about D/E, ICR, etc.
        pan_number=pan_number,
        loan_purpose=state.flags.get("loan_purpose"),
        application_id=state.application_id,
    )

    updated_features = {
        **state.structured_features,
        "promoter_risk_score": intel.get("promoter_risk_score", 0.3),
        "regulatory_risk_score": intel.get("regulatory_risk_score", 0.3),
        "litigation_count": intel.get("litigation_count", 0),
        "gst_bank_mismatch_percent": intel.get("gst_bank_mismatch_percent", 5.0),
    }

    return state.model_copy(update={
        "external_intel": intel,
        "structured_features": updated_features,
        "flags": {**state.flags, "negative_news": intel.get("negative_news_flag", False)},
        "current_node": "research",
        "execution_log": state.execution_log + ["research"],
    })

