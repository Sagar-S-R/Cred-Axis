"""
Node 3: validation_node

Pure deterministic validation — NO LLM.
Calculates data quality metrics and anomaly flags.
"""
from __future__ import annotations

import math

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)


def validation_node(state: CreditAppState) -> CreditAppState:
    """
    Compute deterministic validation metrics from extracted data.
    Updates state.structured_features with computed ratios.
    """
    logger.info(f"[{state.application_id}] Running validation_node")

    data = state.extracted_data
    features: dict = {}
    anomaly_flags: list[str] = []

    # ── Financial ratios ─────────────────────────────────────────────────────
    # Use `or` fallback so that None values (key present but not found by LLM)
    # are treated the same as missing keys.
    total_debt = data.get("total_debt") or 0.0
    total_equity = data.get("total_equity") or 1.0   # avoid div/0
    ebitda = data.get("ebitda") or 0.0
    interest_expense = data.get("interest_expense") or 1.0
    revenue = data.get("revenue") or 0.0
    installed_capacity = data.get("installed_capacity") or 1.0
    actual_production = data.get("actual_production") or 0.0
    cash_flow = data.get("cash_flow_from_operations") or 0.0

    # Debt to Equity
    dte = total_debt / max(total_equity, 1.0)
    features["debt_to_equity"] = round(dte, 4)

    # Interest Coverage Ratio
    icr = ebitda / max(abs(interest_expense), 1.0)
    features["interest_coverage_ratio"] = round(icr, 4)

    # Capacity Utilization [0, 1]
    cap_util = actual_production / max(installed_capacity, 1.0)
    cap_util = max(0.0, min(1.0, cap_util))
    features["capacity_utilization"] = round(cap_util, 4)

    # Revenue volatility (proxy — requires YoY data; mock single-year as 0)
    # Full implementation: use multi-year data from extracted_data
    features["revenue_volatility"] = 0.0

    # Cash flow volatility (proxy)
    cash_flow_vol = abs(cash_flow) / max(revenue, 1.0)
    features["cash_flow_volatility"] = round(min(cash_flow_vol, 5.0), 4)

    # GST-bank mismatch (expected from research node; default 0)
    features["gst_bank_mismatch_percent"] = state.structured_features.get(
        "gst_bank_mismatch_percent", 0.0
    )

    # ── Anomaly detection ─────────────────────────────────────────────────────
    if dte > 5.0:
        anomaly_flags.append("extreme_leverage")
    if icr < 0.5:
        anomaly_flags.append("negative_or_very_low_icr")
    if cap_util < 0.20:
        anomaly_flags.append("critically_low_capacity_utilization")
    if revenue <= 0:
        anomaly_flags.append("zero_or_negative_revenue")

    merged_features = {**state.structured_features, **features}
    updated_flags = {**state.flags, "anomaly_flags": anomaly_flags}

    return state.model_copy(update={
        "structured_features": merged_features,
        "flags": updated_flags,
        "current_node": "validation",
        "execution_log": state.execution_log + ["validation"],
    })
