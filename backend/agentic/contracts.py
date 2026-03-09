"""
Strict Pydantic data contracts for all inter-layer communication.

These contracts enforce type safety at the boundary between:
  * Agentic layer → Backend

Nothing passes from agent to backend without being validated here.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class RiskOutput(BaseModel):
    """Validated risk engine output contract."""
    risk_score: float = Field(..., ge=0.0, le=1.0)
    grade: str = Field(..., pattern="^(LOW|MEDIUM|HIGH)$")
    interest_rate: float = Field(..., ge=0.0)
    approved_limit: float = Field(..., ge=0.0)
    feature_contributions: dict[str, float] = Field(default_factory=dict)
    normalized_features: dict[str, float] = Field(default_factory=dict)


class FeatureVector(BaseModel):
    """Validated structured feature vector passed into risk engine."""
    debt_to_equity: float = Field(..., ge=0.0)
    interest_coverage_ratio: float
    litigation_count: float = Field(..., ge=0.0)
    gst_bank_mismatch_percent: float = Field(..., ge=0.0, le=100.0)
    capacity_utilization: float = Field(..., ge=0.0, le=1.0)
    promoter_risk_score: float = Field(..., ge=0.0, le=1.0)
    regulatory_risk_score: float = Field(..., ge=0.0, le=1.0)
    cash_flow_volatility: float = Field(..., ge=0.0)

    def to_dict(self) -> dict[str, float]:
        return self.model_dump()


class AgentExecutionResult(BaseModel):
    """
    Standard output contract returned to the backend by every agent execution.
    Backend is the only layer that may persist this data.
    """
    requires_human: bool = False
    human_reason: Optional[str] = None
    risk_output: dict[str, Any] = Field(default_factory=dict)
    structured_features: dict[str, Any] = Field(default_factory=dict)
    external_intel: dict[str, Any] = Field(default_factory=dict)
    flags: dict[str, Any] = Field(default_factory=dict)
    cam_summary: dict[str, Any] = Field(default_factory=dict)

    @field_validator("risk_output")
    @classmethod
    def risk_output_must_have_score_if_complete(cls, v: dict) -> dict:
        if v and "risk_score" not in v:
            raise ValueError("risk_output must contain 'risk_score' if non-empty")
        return v
