"""
CreditAppState — the single source of truth for all agentic graph executions.

Rules:
* No free-text memory.
* No chat history inside state.
* All data structured.
* Fully JSON-serializable.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class CreditAppState(BaseModel):
    """Stateful data container threaded through every graph node."""

    # ── Identity ──────────────────────────────────────────────────────────────
    application_id: str

    # ── Raw inputs ────────────────────────────────────────────────────────────
    # List of file paths or base64-encoded document payloads
    raw_documents: list[str] = Field(default_factory=list)

    # ── Extracted / structured data ───────────────────────────────────────────
    extracted_data: dict[str, Any] = Field(default_factory=dict)
    structured_features: dict[str, Any] = Field(default_factory=dict)
    external_intel: dict[str, Any] = Field(default_factory=dict)
    qualitative_signals: dict[str, Any] = Field(default_factory=dict)

    # ── Risk outputs ──────────────────────────────────────────────────────────
    risk_output: dict[str, Any] = Field(default_factory=dict)

    # ── CAM ───────────────────────────────────────────────────────────────────
    cam_summary: dict[str, Any] = Field(default_factory=dict)

    # ── Versioning (assigned by backend, not here) ────────────────────────────
    version_number: Optional[int] = None

    # ── Control-mode modification context ─────────────────────────────────────
    modification_object: Optional[dict[str, Any]] = None

    # ── Flags ─────────────────────────────────────────────────────────────────
    flags: dict[str, Any] = Field(default_factory=dict)

    # ── HITL ─────────────────────────────────────────────────────────────────
    requires_human: bool = False
    human_reason: Optional[str] = None

    # ── Progress tracking ────────────────────────────────────────────────────
    current_node: Optional[str] = None
    execution_log: list[str] = Field(default_factory=list)

    model_config = {"arbitrary_types_allowed": True}

    def log_node(self, node_name: str) -> "CreditAppState":
        """Return a new state with node appended to execution log."""
        updated_log = self.execution_log + [node_name]
        return self.model_copy(update={"current_node": node_name, "execution_log": updated_log})

    def to_output_contract(self) -> dict:
        """
        Produce the standard output contract returned to the backend.

        Backend handles persistence of all fields below.
        """
        return {
            "requires_human": self.requires_human,
            "human_reason": self.human_reason,
            "risk_output": self.risk_output,
            "structured_features": self.structured_features,
            "external_intel": self.external_intel,
            "flags": self.flags,
            "cam_summary": self.cam_summary,
        }
