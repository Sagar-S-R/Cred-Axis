"""
LangGraph graph definitions for CredAxis.

Three graphs:
  1. initial_graph  — full analysis pipeline
  2. control_graph  — control-mode modification pipeline
  3. resume_graph   — HITL resume pipeline

Each graph is a LangGraph StateGraph[CreditAppState].
HITL interrupts are handled via LangGraph's interrupt_before mechanism.
"""
from __future__ import annotations

from langgraph.graph import StateGraph, END

from agentic.state import CreditAppState
from agentic.nodes import (
    document_detection_node,
    extraction_node,
    validation_node,
    research_node,
    qualitative_node,
    feature_engineering_node,
    risk_engine_node,
    cam_generation_node,
    control_interpreter_node,
    resume_node,
)


def _should_interrupt(state: CreditAppState) -> str:
    """Conditional edge: if requires_human → end (interrupt); else continue."""
    if state.requires_human:
        return "interrupt"
    return "continue"


# ─── Graph 1: Initial Analysis ───────────────────────────────────────────────

def build_initial_graph() -> StateGraph:
    """
    Full credit analysis pipeline:
    document_detection → extraction → validation → research →
    qualitative → feature_engineering → risk_engine → cam_generation → END
    """
    g = StateGraph(CreditAppState)

    g.add_node("document_detection", document_detection_node)
    g.add_node("extraction", extraction_node)
    g.add_node("validation", validation_node)
    g.add_node("research", research_node)
    g.add_node("qualitative", qualitative_node)
    g.add_node("feature_engineering", feature_engineering_node)
    g.add_node("risk_engine", risk_engine_node)
    g.add_node("cam_generation", cam_generation_node)

    g.set_entry_point("document_detection")
    g.add_edge("document_detection", "extraction")

    # After extraction, check for HITL interrupt
    g.add_conditional_edges(
        "extraction",
        _should_interrupt,
        {"interrupt": END, "continue": "validation"},
    )

    g.add_edge("validation", "research")
    g.add_edge("research", "qualitative")
    g.add_edge("qualitative", "feature_engineering")

    # After feature engineering, check for HITL
    g.add_conditional_edges(
        "feature_engineering",
        _should_interrupt,
        {"interrupt": END, "continue": "risk_engine"},
    )

    g.add_edge("risk_engine", "cam_generation")
    g.add_edge("cam_generation", END)

    return g


# ─── Graph 2: Control Mode ───────────────────────────────────────────────────

def build_control_graph() -> StateGraph:
    """
    Control-mode pipeline:
    control_interpreter → feature_engineering → risk_engine → END
    """
    g = StateGraph(CreditAppState)

    g.add_node("control_interpreter", control_interpreter_node)
    g.add_node("feature_engineering", feature_engineering_node)
    g.add_node("risk_engine", risk_engine_node)

    g.set_entry_point("control_interpreter")

    g.add_conditional_edges(
        "control_interpreter",
        _should_interrupt,
        {"interrupt": END, "continue": "feature_engineering"},
    )

    g.add_conditional_edges(
        "feature_engineering",
        _should_interrupt,
        {"interrupt": END, "continue": "risk_engine"},
    )

    g.add_edge("risk_engine", END)

    return g


# ─── Graph 3: HITL Resume ────────────────────────────────────────────────────

def build_resume_graph() -> StateGraph:
    """
    HITL resume pipeline — re-runs full pipeline with hitl_override flag.

    Flow:
      document_detection → extraction (HITL bypassed via hitl_override flag)
        → resume_node (applies human corrections on top of freshly extracted data)
        → validation → research → qualitative → feature_engineering
        → risk_engine → cam_generation → END

    CRITICAL: executor.resume() must set flags={"hitl_override": True} in the
    initial state so that extraction_node skips the HITL confidence check.
    This ensures the orchestrator always receives real financial data, not an
    empty extracted_data dict.
    """
    g = StateGraph(CreditAppState)

    g.add_node("document_detection", document_detection_node)
    g.add_node("extraction", extraction_node)       # hitl_override bypasses HITL check
    g.add_node("resume", resume_node)               # applies human corrections
    g.add_node("validation", validation_node)
    g.add_node("research", research_node)
    g.add_node("qualitative", qualitative_node)
    g.add_node("feature_engineering", feature_engineering_node)
    g.add_node("risk_engine", risk_engine_node)
    g.add_node("cam_generation", cam_generation_node)

    g.set_entry_point("document_detection")
    g.add_edge("document_detection", "extraction")
    g.add_edge("extraction", "resume")
    g.add_edge("resume", "validation")
    g.add_edge("validation", "research")
    g.add_edge("research", "qualitative")
    g.add_edge("qualitative", "feature_engineering")

    g.add_conditional_edges(
        "feature_engineering",
        _should_interrupt,
        {"interrupt": END, "continue": "risk_engine"},
    )

    g.add_edge("risk_engine", "cam_generation")
    g.add_edge("cam_generation", END)

    return g
