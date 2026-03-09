"""
Node 5: qualitative_node

Interprets officer notes and converts them to numeric signals.
No decision-making — pure signal conversion.
"""
from __future__ import annotations

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)

# Keyword → signal strength mapping (0.0 = positive, 1.0 = negative)
KEYWORD_SIGNAL_MAP = {
    # Positive signals (reduce risk)
    "excellent": -0.2,
    "strong": -0.15,
    "stable": -0.1,
    "diversified": -0.1,
    "compliant": -0.1,
    "growing": -0.1,
    "profitable": -0.15,
    # Negative signals (increase risk)
    "concern": 0.15,
    "risk": 0.10,
    "volatile": 0.20,
    "declining": 0.20,
    "loss": 0.25,
    "litigation": 0.15,
    "disputed": 0.20,
    "overdue": 0.25,
    "delayed": 0.15,
    "default": 0.30,
}


def qualitative_node(state: CreditAppState) -> CreditAppState:
    """
    Parse officer notes from modification_object or flags.
    Produce numeric qualitative signals.
    """
    logger.info(f"[{state.application_id}] Running qualitative_node")

    notes: str = ""
    if state.modification_object:
        notes = state.modification_object.get("officer_instruction", "")
    if not notes:
        notes = state.flags.get("officer_notes", "")

    signals = _parse_qualitative_signals(notes)

    return state.model_copy(update={
        "qualitative_signals": signals,
        "current_node": "qualitative",
        "execution_log": state.execution_log + ["qualitative"],
    })


def _parse_qualitative_signals(notes: str) -> dict[str, float]:
    """
    Convert natural language notes into numeric signals.
    Returns a dict of signal_name → value.
    """
    if not notes:
        return {"qualitative_adjustment": 0.0, "officer_sentiment": 0.0}

    lower_notes = notes.lower()
    cumulative_signal = 0.0
    matched_count = 0

    for keyword, signal in KEYWORD_SIGNAL_MAP.items():
        if keyword in lower_notes:
            cumulative_signal += signal
            matched_count += 1

    # Normalize to [-1, 1] range
    if matched_count > 0:
        avg_signal = cumulative_signal / matched_count
    else:
        avg_signal = 0.0

    sentiment = max(-1.0, min(1.0, avg_signal))

    return {
        "qualitative_adjustment": round(sentiment, 4),
        "officer_sentiment": round(sentiment, 4),
        "keywords_matched": matched_count,
        "raw_notes_length": len(notes),
    }
