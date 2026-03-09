"""Pydantic schemas for DecisionVersion domain."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from models.decision_version import VersionStatus


class DecisionVersionCreate(BaseModel):
    application_id: uuid.UUID
    version_number: int
    parent_version: Optional[int] = None
    modified_features: Optional[dict] = None
    risk_score: Optional[float] = None
    interest_rate: Optional[float] = None
    approved_limit: Optional[float] = None
    risk_grade: Optional[str] = None
    full_risk_output: Optional[dict] = None
    feature_snapshot: Optional[dict] = None
    weight_config_snapshot: Optional[dict] = None
    created_by: str = Field(..., min_length=1, max_length=255)


class DecisionVersionResponse(BaseModel):
    version_id: uuid.UUID
    application_id: uuid.UUID
    version_number: int
    parent_version: Optional[int] = None
    modified_features: Optional[dict] = None
    risk_score: Optional[float] = None
    interest_rate: Optional[float] = None
    approved_limit: Optional[float] = None
    risk_grade: Optional[str] = None
    full_risk_output: Optional[dict] = None
    feature_snapshot: Optional[dict] = None
    status: VersionStatus
    created_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VersionActionResponse(BaseModel):
    """Generic response for approve/reject actions."""
    version_id: uuid.UUID
    version_number: int
    status: VersionStatus
    message: str
