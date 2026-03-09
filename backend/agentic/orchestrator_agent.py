"""
orchestrator_agent.py — Main Credit Intelligence Orchestrator

THIS is the actual agentic layer. Unlike the old web_search_agent which made
generic searches regardless of financial data, this agent:

  1. Reads the FULL extracted financial profile (revenue, debt, equity, ICR, D/E...)
  2. Computes credit ratios and AUTO-DETECTS red flags
  3. The Groq LLM REASONS: "D/E=2.5x is critical → search DRT cases"
  4. Runs targeted Tavily searches based on what it finds
  5. Follows up: "Found 3 DRT cases → now check regulatory exposure"
  6. Synthesises everything into structured credit intelligence with reasoning trail

Architecture:
    research_node
        └─► run_orchestrator(company_name, financial_profile, pan, purpose, app_id)
                ├── _build_financial_context() → ratios + red-flag annotations
                └─► LangGraph ReAct agent (Groq LLM)
                        ├── search_litigation(targeted query)
                        ├── search_regulatory(targeted query)
                        ├── search_financial_news(targeted query)
                        ├── search_promoter_background(targeted query)
                        └── search_sector_risk(targeted query)
                Returns: OrchestratorIntelResult dict
"""
from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

from utils.llm import get_llm
from utils.logger import get_logger

logger = get_logger(__name__)


# ─── System Prompt ────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a senior credit risk analyst at a leading Indian NBFC with 15 years of experience.
You are evaluating a corporate loan application using real-time web intelligence.

YOUR WORKFLOW:
1. Read the financial profile and computed ratios carefully
2. Prioritise the TOP 2-3 risk dimensions based on red flags detected
3. Search specifically — always include company name, risk dimension, and year
4. After each result, decide: "Need to dig deeper here, or move to next risk?"
5. Stop when you have enough evidence to score confidently (max 8 tool calls)

SEARCH STRATEGY based on financial signals:
- D/E > 2.0x          → start with search_litigation (DRT, debt default, restructuring)
- ICR < 1.5x          → search_financial_news (NPA watch, credit downgrade)
- Net profit negative  → search_financial_news (distress signals)
- Loan > ₹10Cr        → always include search_promoter_background
- Any red flag found   → always add search_regulatory

QUERY GUIDELINES — BE SPECIFIC, NOT GENERIC:
✓ "[Company] DRT tribunal debt default bank 2024"
✓ "[Company] SEBI notice penalty violation 2023 2024"
✓ "[Company] GST evasion IT raid enforcement director"
✓ "[Promoter name] [Company] background reputation other ventures"
✗ "[Company] news"        — too generic, wastes a search
✗ "[Company] problems"    — too vague

After all searches, respond with ONLY this JSON (absolutely no other text):
{
  "promoter_risk_score": <float 0.0-1.0, higher = riskier promoter>,
  "regulatory_risk_score": <float 0.0-1.0, higher = riskier compliance profile>,
  "negative_news_flag": <true or false>,
  "litigation_count": <int, estimated active/recent cases found>,
  "gst_bank_mismatch_percent": <float 0-100, estimate from regulatory findings>,
  "negative_news_summary": "<one specific sentence about worst finding, or 'None found'>",
  "regulatory_issues": "<one specific sentence about worst regulatory finding, or 'None found'>",
  "litigation_summary": "<one specific sentence about worst litigation finding, or 'None found'>",
  "key_risk_factors": ["<specific factor 1>", "<specific factor 2>", "<specific factor 3>"],
  "reasoning_trail": "<2-3 sentences: what you searched, key findings, why you assigned these specific scores>",
  "search_confidence": <float 0.0-1.0: 0.9=confirmed info found, 0.6=partial info, 0.3=no results/generic>
}
"""


# ─── Tool Factory ─────────────────────────────────────────────────────────────

def _make_tools(api_key: str) -> list:
    """
    Create 5 specialised credit intelligence search tools.
    Each tool appends domain-specific suffixes to guide Tavily results.
    """

    def _search(
        query: str,
        suffix: str = "",
        topic: str = "general",
        depth: str = "advanced",
        max_results: int = 5,
    ) -> str:
        """Direct Tavily API call with formatted output."""
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        full_query = f"{query} {suffix}".strip()
        try:
            kwargs: dict[str, Any] = {
                "query": full_query,
                "search_depth": depth,
                "max_results": max_results,
                "include_answer": True,
            }
            if topic == "news":
                kwargs["topic"] = "news"
            resp = client.search(**kwargs)

            parts = []
            if resp.get("answer"):
                parts.append(f"SUMMARY: {resp['answer']}\n")
            for r in resp.get("results", []):
                title = r.get("title", "")
                content = r.get("content", "")[:500]
                url = r.get("url", "")
                parts.append(f"[{title}]\n{content}\n({url})")
            return "\n\n---\n\n".join(parts) or "No relevant results found."
        except Exception as e:
            return f"Search error: {e}"

    @tool
    def search_litigation(query: str) -> str:
        """
        Search for court cases, DRT (Debt Recovery Tribunal) proceedings,
        insolvency petitions, fraud allegations, or any legal disputes.
        Use queries like: "[Company Name] DRT debt default bank lawsuit 2024"
        """
        return _search(query, "court DRT insolvency tribunal lawsuit fraud India")

    @tool
    def search_regulatory(query: str) -> str:
        """
        Search for SEBI notices, RBI penalties, GST department raids,
        ED (Enforcement Directorate) actions, Income Tax searches, MCA violations.
        Use queries like: "[Company Name] SEBI RBI GST penalty notice 2024"
        """
        return _search(query, "SEBI RBI GST ED Income Tax MCA enforcement penalty notice India")

    @tool
    def search_financial_news(query: str) -> str:
        """
        Search for credit rating changes, NPA classification, loan restructuring,
        earnings results, or financial stress signals.
        Use queries like: "[Company Name] credit rating NPA downgrade 2024"
        """
        return _search(
            query,
            "credit rating NPA downgrade restructuring financial stress India 2024 2025",
            topic="news",
        )

    @tool
    def search_promoter_background(query: str) -> str:
        """
        Search for promoter/director background, their other companies,
        past defaults, criminal history, or reputation issues.
        Use queries like: "[Company Name] promoter director track record India"
        """
        return _search(query, "promoter director founder background companies history India")

    @tool
    def search_sector_risk(query: str) -> str:
        """
        Search for sector-specific risks, industry headwinds, commodity exposure,
        or policy changes affecting the sector.
        Use queries like: "[Sector] industry outlook regulation RBI India 2025"
        """
        return _search(
            query,
            "sector industry risk outlook regulation India 2025",
            depth="basic",
            max_results=4,
        )

    return [
        search_litigation,
        search_regulatory,
        search_financial_news,
        search_promoter_background,
        search_sector_risk,
    ]


# ─── Financial Context Builder ─────────────────────────────────────────────────

def _build_financial_context(
    company_name: str,
    profile: dict[str, Any],
    pan_number: str | None,
    loan_purpose: str | None,
) -> str:
    """
    Compute credit ratios from raw financials and annotate red flags.
    The richer this context, the better the LLM's search strategy.
    """

    def safe(val: Any, fallback: float = 0.0) -> float:
        if isinstance(val, (int, float)) and val is not None:
            return float(val)
        return float(fallback)

    revenue = safe(profile.get("revenue"))
    ebitda = safe(profile.get("ebitda"))
    net_profit = safe(profile.get("net_profit"))
    total_debt = safe(profile.get("total_debt"))
    total_equity = safe(profile.get("total_equity"), 1.0)
    interest_expense = safe(profile.get("interest_expense"), 1.0)
    cash_flow = safe(profile.get("cash_flow_from_operations"))
    total_assets = safe(profile.get("total_assets"), 1.0)
    installed_cap = safe(profile.get("installed_capacity"))
    actual_prod = safe(profile.get("actual_production"))

    # Computed ratios
    de_ratio = total_debt / max(total_equity, 1.0)
    icr = ebitda / max(interest_expense, 1.0)
    roa = (net_profit / max(total_assets, 1.0)) * 100
    dscr = cash_flow / max(interest_expense, 1.0)
    cap_util = (actual_prod / installed_cap) if installed_cap > 0 else 0.0
    ebitda_margin = (ebitda / max(revenue, 1.0)) * 100

    # Auto-detect red flags — these tell the LLM what to search
    red_flags: list[str] = []
    if de_ratio > 2.0:
        red_flags.append(
            f"🔴 CRITICAL: D/E = {de_ratio:.2f}x — severe over-leverage. "
            "Prioritise search_litigation for DRT cases and debt defaults."
        )
    elif de_ratio > 1.5:
        red_flags.append(
            f"🟡 HIGH: D/E = {de_ratio:.2f}x — elevated leverage. "
            "Check debt servicing history and promoter credibility."
        )

    if icr < 1.5:
        red_flags.append(
            f"🔴 CRITICAL: ICR = {icr:.2f}x — debt servicing severely strained. "
            "Use search_financial_news for NPA/downgrade signals immediately."
        )
    elif icr < 2.5:
        red_flags.append(
            f"🟡 MODERATE: ICR = {icr:.2f}x — thin coverage buffer. "
            "Monitor for credit stress using search_financial_news."
        )

    if net_profit < 0:
        red_flags.append(
            "🔴 CRITICAL: Net profit is NEGATIVE — company is loss-making. "
            "Check search_financial_news for financial distress, write-offs."
        )

    if cap_util < 0.5 and installed_cap > 0:
        red_flags.append(
            f"🟡 LOW capacity utilization ({cap_util:.0%}) — demand or operational issues. "
            "Check search_sector_risk for industry headwinds."
        )

    if ebitda_margin < 10:
        red_flags.append(
            f"🟡 Thin EBITDA margin ({ebitda_margin:.1f}%) — limited operating buffer. "
            "Look for sector-level pricing pressure."
        )

    if dscr < 1.0:
        red_flags.append(
            f"🔴 Cash flow covers only {dscr:.2f}x of interest — acute liquidity risk. "
            "Check search_regulatory for any enforcement actions."
        )

    if not red_flags:
        red_flags.append(
            "✅ No major financial red flags. Conduct standard background checks: "
            "promoter track record, regulatory compliance, sector risks."
        )

    # Traffic-light summary
    def tl(val: float, bad: float, warn: float, higher_is_worse: bool = True) -> str:
        if higher_is_worse:
            return "🔴" if val > bad else ("🟡" if val > warn else "🟢")
        else:
            return "🔴" if val < bad else ("🟡" if val < warn else "🟢")

    pan_line = f"\nPAN: {pan_number}" if pan_number else ""
    purpose_line = f"\nLoan Purpose: {loan_purpose}" if loan_purpose else ""

    return (
        f"COMPANY FINANCIAL PROFILE — CREDIT INTELLIGENCE RESEARCH REQUEST\n"
        f"{'=' * 60}\n"
        f"Company: {company_name}{pan_line}{purpose_line}\n\n"
        f"EXTRACTED FINANCIALS (FY2024):\n"
        f"  Revenue:              ₹{revenue:>18,.0f}\n"
        f"  EBITDA:               ₹{ebitda:>18,.0f}  ({ebitda_margin:.1f}% margin)\n"
        f"  Net Profit:           ₹{net_profit:>18,.0f}\n"
        f"  Total Debt:           ₹{total_debt:>18,.0f}\n"
        f"  Total Equity:         ₹{total_equity:>18,.0f}\n"
        f"  Interest Expense:     ₹{interest_expense:>18,.0f}\n"
        f"  Cash Flow (Ops):      ₹{cash_flow:>18,.0f}\n"
        f"  Total Assets:         ₹{total_assets:>18,.0f}\n"
        f"  Capacity Utilization: {cap_util:>18.0%}\n\n"
        f"COMPUTED CREDIT RATIOS:\n"
        f"  D/E Ratio:            {de_ratio:>8.2f}x  {tl(de_ratio, 2.0, 1.5)}\n"
        f"  Interest Coverage:    {icr:>8.2f}x  {tl(icr, 1.5, 2.5, higher_is_worse=False)}\n"
        f"  Return on Assets:     {roa:>8.2f}%  {tl(roa, -1, 5, higher_is_worse=False)}\n"
        f"  Debt Service Coverage:{dscr:>8.2f}x  {tl(dscr, 1.0, 1.5, higher_is_worse=False)}\n\n"
        f"AUTO-DETECTED RED FLAGS (use these to prioritise searches):\n"
        + "\n".join(f"  {f}" for f in red_flags)
        + f"\n\nTASK: Research '{company_name}' for credit risk starting with the most critical red flags.\n"
        f"Use specific, targeted queries. After 3-8 searches, return the JSON output."
    )


# ─── Core ReAct Agent Runner ──────────────────────────────────────────────────

def _run_react_orchestrator(
    company_name: str,
    financial_profile: dict[str, Any],
    pan_number: str | None,
    loan_purpose: str | None,
    application_id: str,
    settings,
) -> dict[str, Any]:
    """Run the Groq+Tavily ReAct orchestrator and parse structured output."""
    from langgraph.prebuilt import create_react_agent

    logger.info(f"[{application_id}] Starting orchestrator for '{company_name}'")

    llm = get_llm(temperature=0.0)
    tools = _make_tools(settings.TAVILY_API_KEY)
    agent = create_react_agent(llm, tools)

    financial_context = _build_financial_context(
        company_name, financial_profile, pan_number, loan_purpose
    )

    result = agent.invoke(
        {
            "messages": [
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=financial_context),
            ]
        },
        config={"recursion_limit": 30},
    )

    messages = result["messages"]
    last_ai_msg = messages[-1].content

    # Count actual tool calls made
    tool_call_count = sum(
        1 for m in messages
        if hasattr(m, "type") and getattr(m, "type", "") == "tool"
    )
    logger.info(
        f"[{application_id}] Orchestrator completed — {tool_call_count} tool calls"
    )

    parsed = _extract_json(last_ai_msg)
    if parsed:
        logger.info(
            f"[{application_id}] Intel result — "
            f"promoter_risk={parsed.get('promoter_risk_score', '?')} "
            f"regulatory_risk={parsed.get('regulatory_risk_score', '?')} "
            f"negative_news={parsed.get('negative_news_flag', '?')} "
            f"litigation={parsed.get('litigation_count', '?')} "
            f"confidence={parsed.get('search_confidence', '?')}"
        )
        return parsed

    raise ValueError(
        f"Orchestrator final message did not contain valid JSON. "
        f"Last message snippet: {last_ai_msg[:300]}"
    )


# ─── Public Entry Point ────────────────────────────────────────────────────────

def run_orchestrator(
    company_name: str,
    financial_profile: dict[str, Any],
    pan_number: str | None = None,
    loan_purpose: str | None = None,
    application_id: str = "unknown",
) -> dict[str, Any]:
    """
    Main entry point. Runs the credit intelligence orchestrator.

    Args:
        company_name:     Full registered company name
        financial_profile: Extracted financials from extraction_node
                          (revenue, ebitda, total_debt, total_equity, ...)
        pan_number:        Optional PAN for search disambiguation
        loan_purpose:      Loan purpose (expansion, machinery, working capital...)
        application_id:    For logging

    Returns:
        OrchestratorIntelResult dict with risk scores + reasoning_trail
    """
    from core.config import settings

    if not settings.TAVILY_API_KEY or settings.TAVILY_API_KEY == "your-tavily-api-key-here":
        logger.warning(
            f"[{application_id}] TAVILY_API_KEY not set — falling back to LLM-only analysis"
        )
        return _llm_only_fallback(company_name, financial_profile, application_id)

    try:
        return _run_react_orchestrator(
            company_name, financial_profile, pan_number, loan_purpose,
            application_id, settings,
        )
    except Exception as exc:
        logger.error(
            f"[{application_id}] Orchestrator failed: {exc} — falling back to LLM-only"
        )
        return _llm_only_fallback(company_name, financial_profile, application_id)


# ─── LLM-only Fallback ────────────────────────────────────────────────────────

def _llm_only_fallback(
    company_name: str,
    financial_profile: dict[str, Any],
    application_id: str,
) -> dict[str, Any]:
    """
    Fallback when Tavily is unavailable.
    Uses Groq training knowledge but gives it the computed ratios for
    better (though not live) risk assessment.
    """
    from utils.llm import call_llm_json

    logger.info(f"[{application_id}] LLM-only fallback for '{company_name}'")

    def safe(v: Any) -> float:
        return float(v) if isinstance(v, (int, float)) and v else 0.0

    de = safe(financial_profile.get("total_debt", 0)) / max(safe(financial_profile.get("total_equity", 1)), 1)
    icr = safe(financial_profile.get("ebitda", 0)) / max(safe(financial_profile.get("interest_expense", 1)), 1)
    profit = safe(financial_profile.get("net_profit", 0))

    prompt = f"""You are a credit analyst. Assess the Indian company "{company_name}" for credit risk.

Financial ratios:
- D/E Ratio: {de:.2f}x
- Interest Coverage: {icr:.2f}x  
- Net Profit: ₹{profit:,.0f}

Based on your training knowledge about this company and Indian credit markets, return ONLY this JSON:
{{
  "promoter_risk_score": <float 0.0-1.0>,
  "regulatory_risk_score": <float 0.0-1.0>,
  "negative_news_flag": <true or false>,
  "litigation_count": <int>,
  "gst_bank_mismatch_percent": <float>,
  "negative_news_summary": "<summary or 'No live data available'>",
  "regulatory_issues": "<summary or 'No live data available'>",
  "litigation_summary": "<summary or 'No live data available'>",
  "key_risk_factors": ["<factor based on financial ratios>"],
  "reasoning_trail": "LLM-only assessment. D/E={de:.2f}x, ICR={icr:.2f}x used for scoring.",
  "search_confidence": 0.3
}}"""

    try:
        result = call_llm_json(prompt, application_id)
        result["search_confidence"] = min(result.get("search_confidence", 0.3), 0.4)
        return result
    except Exception:
        return _conservative_defaults()


def _conservative_defaults() -> dict[str, Any]:
    return {
        "promoter_risk_score": 0.35,
        "regulatory_risk_score": 0.25,
        "negative_news_flag": False,
        "litigation_count": 2,
        "gst_bank_mismatch_percent": 8.5,
        "negative_news_summary": "Data unavailable",
        "regulatory_issues": "Data unavailable",
        "litigation_summary": "Data unavailable",
        "key_risk_factors": ["Insufficient data for assessment"],
        "reasoning_trail": "Conservative defaults — analysis failed.",
        "search_confidence": 0.1,
    }


# ─── JSON Extraction ──────────────────────────────────────────────────────────

def _extract_json(text: str) -> dict[str, Any] | None:
    """Robustly extract the first JSON object from LLM response."""
    # Strip code fences
    try:
        raw = re.sub(r"^```(?:json)?\s*", "", text.strip())
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        pass

    # Find outermost JSON object by counting braces
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start : i + 1])
                except (json.JSONDecodeError, ValueError):
                    pass
    return None
