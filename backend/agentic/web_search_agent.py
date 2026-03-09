"""
Web Search Sub-Agent — Tavily + Groq ReAct agent for company intelligence.

This is a fully autonomous sub-agent that:
  1. Runs multiple targeted Tavily searches (news, litigation, regulatory, GST)
  2. Synthesizes results using Groq (LLaMA-3)
  3. Returns a structured intel dict that feeds into risk scoring

Architecture:
    research_node
        └─► run_web_search_agent(company_name, pan_number)
                └─► LangGraph ReAct agent
                        ├── tavily_web_search      (general + news)
                        ├── tavily_news_search     (topic=news)
                        ├── litigation_search      (court/lawsuit focused)
                        └── regulatory_search      (SEBI/RBI/GST focused)
                Returns: WebIntelResult dict
"""
from __future__ import annotations

import json
import re
from typing import Any

from utils.logger import get_logger

logger = get_logger(__name__)


# ─── Tool definitions ─────────────────────────────────────────────────────────

def _make_tavily_tools(api_key: str):
    """Build Tavily search tools with different specializations."""
    from langchain_community.tools.tavily_search import TavilySearchResults
    import os
    os.environ["TAVILY_API_KEY"] = api_key

    general_search = TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_answer=True,
        include_raw_content=False,
        name="web_search",
        description=(
            "Search the web for general information about a company. "
            "Use for financial performance, background, reputation."
        ),
    )

    news_search = TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        topic="news",
        include_answer=True,
        include_raw_content=False,
        name="news_search",
        description=(
            "Search for recent news about a company. "
            "Use for controversies, negative press, market news."
        ),
    )

    litigation_search = TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_answer=True,
        include_raw_content=False,
        name="litigation_search",
        description=(
            "Search for legal cases, court proceedings, or lawsuits involving a company. "
            "Use for litigation history, pending cases, fraud allegations."
        ),
    )

    regulatory_search = TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_answer=True,
        include_raw_content=False,
        name="regulatory_search",
        description=(
            "Search for regulatory actions against a company. "
            "Use for SEBI notices, RBI penalties, GST evasion, MCA violations, ED/CBI cases."
        ),
    )

    return [general_search, news_search, litigation_search, regulatory_search]


# ─── System prompt ────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a senior credit intelligence analyst at an Indian NBFC.
Your job is to research a company and produce a structured risk intelligence report.

You have access to real-time web search tools:
- web_search: general company info and background
- news_search: recent news and press coverage
- litigation_search: court cases, lawsuits, legal disputes
- regulatory_search: SEBI/RBI/GST/ED regulatory actions

Research strategy:
1. Search for negative news and controversies
2. Search for litigation / court cases
3. Search for regulatory violations (SEBI, RBI, GST, ED, CBI)
4. Search for promoter/founder background issues

After all searches, synthesize your findings into this EXACT JSON structure:
{
  "promoter_risk_score": <float 0.0-1.0, higher = riskier>,
  "regulatory_risk_score": <float 0.0-1.0, higher = riskier>,
  "negative_news_flag": <true or false>,
  "litigation_count": <int, estimated active/recent cases>,
  "gst_bank_mismatch_percent": <float 0-100, estimated based on available info>,
  "negative_news_summary": "<one sentence, or 'None found'>"
  "regulatory_issues": "<one sentence summary, or 'None found'>",
  "litigation_summary": "<one sentence summary, or 'None found'>",
  "search_confidence": <float 0.0-1.0, how reliable the gathered information is>
}

IMPORTANT:
- Base everything ONLY on search results — never fabricate
- If no negative information is found, return low risk scores (0.1-0.2)
- If information is insufficient, set search_confidence below 0.5
- Return ONLY the JSON object, no other text
"""


# ─── Main entry point ─────────────────────────────────────────────────────────

def run_web_search_agent(
    company_name: str,
    pan_number: str | None = None,
    application_id: str = "unknown",
) -> dict[str, Any]:
    """
    Run the web search sub-agent for a company.

    Args:
        company_name: Full registered company name
        pan_number: Optional PAN to narrow search
        application_id: For logging

    Returns:
        Intel dict matching WebIntelResult schema
    """
    from core.config import settings

    if not settings.TAVILY_API_KEY:
        logger.warning(
            f"[{application_id}] TAVILY_API_KEY not set — falling back to LLM-only research"
        )
        return _llm_only_research(company_name, application_id)

    try:
        return _run_react_agent(company_name, pan_number, application_id, settings)
    except Exception as exc:
        logger.error(
            f"[{application_id}] Web search agent failed: {exc} — "
            "falling back to LLM-only research"
        )
        return _llm_only_research(company_name, application_id)


def _run_react_agent(
    company_name: str,
    pan_number: str | None,
    application_id: str,
    settings,
) -> dict[str, Any]:
    """Run the LangGraph ReAct agent with Tavily tools."""
    from langgraph.prebuilt import create_react_agent
    from langchain_core.messages import HumanMessage, SystemMessage
    from utils.llm import get_llm

    logger.info(f"[{application_id}] Starting web search sub-agent for '{company_name}'")

    llm = get_llm(temperature=0.0)
    tools = _make_tavily_tools(settings.TAVILY_API_KEY)
    agent = create_react_agent(llm, tools)

    pan_context = f" (PAN: {pan_number})" if pan_number else ""
    user_message = (
        f"Research the Indian company: \"{company_name}\"{pan_context}\n\n"
        "Conduct targeted searches across all four dimensions: "
        "general background, recent news, litigation, and regulatory actions. "
        "Then synthesize findings into the required JSON format."
    )

    result = agent.invoke({
        "messages": [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ]
    })

    # Extract the last AI message
    last_msg = result["messages"][-1].content
    logger.info(f"[{application_id}] Web search agent completed")

    # Parse JSON from response
    parsed = _extract_json(last_msg)
    if parsed:
        logger.info(
            f"[{application_id}] Web intel: "
            f"promoter_risk={parsed.get('promoter_risk_score', '?')} "
            f"regulatory_risk={parsed.get('regulatory_risk_score', '?')} "
            f"negative_news={parsed.get('negative_news_flag', '?')}"
        )
        return parsed

    raise ValueError("Agent response did not contain valid JSON")


def _llm_only_research(company_name: str, application_id: str) -> dict[str, Any]:
    """
    Fallback: Use Groq training knowledge without live web search.
    Clearly marked with low search_confidence.
    """
    from utils.llm import call_llm_json

    logger.info(f"[{application_id}] Running LLM-only research for '{company_name}'")

    prompt = f"""
You are a credit analyst. Based on your training knowledge, provide a risk assessment
for the Indian company "{company_name}".

Return ONLY this JSON (no other text):
{{
  "promoter_risk_score": <float 0.0-1.0>,
  "regulatory_risk_score": <float 0.0-1.0>,
  "negative_news_flag": <true or false>,
  "litigation_count": <int>,
  "gst_bank_mismatch_percent": <float 0-100>,
  "negative_news_summary": "<summary or 'No information available'>",
  "regulatory_issues": "<summary or 'No information available'>",
  "litigation_summary": "<summary or 'No information available'>",
  "search_confidence": 0.3
}}

Note: search_confidence is 0.3 because this is based on training data only, not live search.
If the company is unknown to you, return conservative mid-range values.
"""
    try:
        result = call_llm_json(prompt, application_id)
        result["search_confidence"] = min(result.get("search_confidence", 0.3), 0.4)
        return result
    except Exception:
        return _conservative_defaults()


def _conservative_defaults() -> dict[str, Any]:
    """Safe fallback when all else fails."""
    return {
        "promoter_risk_score": 0.35,
        "regulatory_risk_score": 0.25,
        "negative_news_flag": False,
        "litigation_count": 2,
        "gst_bank_mismatch_percent": 8.5,
        "negative_news_summary": "Data unavailable",
        "regulatory_issues": "Data unavailable",
        "litigation_summary": "Data unavailable",
        "search_confidence": 0.1,
    }


def _extract_json(text: str) -> dict | None:
    """Extract the first JSON object from a string."""
    # Try direct parse first
    try:
        raw = text.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Find embedded JSON object
    match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)?\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None
