"""Pydantic schemas for Application domain."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from models.application import AnalysisProgressStage, ApplicationStatus


# ─── Request schemas ─────────────────────────────────────────────────────────

class ApplicationCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    created_by: str = Field(default="analyst", min_length=1, max_length=255)
    pan_number: Optional[str] = Field(None, max_length=20)
    contact_email: Optional[str] = Field(None, max_length=255)
    requested_loan_amount: Optional[float] = None
    loan_purpose: Optional[str] = Field(None, max_length=500)
    document_paths: Optional[list[str]] = None


class ApplicationUpdate(BaseModel):
    status: Optional[ApplicationStatus] = None
    active_version: Optional[int] = None
    analysis_progress_stage: Optional[AnalysisProgressStage] = None
    hitl_reason: Optional[str] = None


# ─── Response schemas ─────────────────────────────────────────────────────────

class ApplicationResponse(BaseModel):
    application_id: uuid.UUID
    company_name: str
    created_by: str
    pan_number: Optional[str] = None
    contact_email: Optional[str] = None
    requested_loan_amount: Optional[float] = None
    loan_purpose: Optional[str] = None
    document_paths: Optional[list[str]] = None
    created_at: datetime
    updated_at: datetime
    status: ApplicationStatus
    active_version: Optional[int] = None
    thread_id: str
    analysis_progress_stage: Optional[AnalysisProgressStage] = None
    hitl_reason: Optional[str] = None

    model_config = {"from_attributes": True}


class ApplicationSummary(BaseModel):
    """Lightweight summary returned by GET /applications/{id}."""
    application_id: uuid.UUID
    company_name: str
    pan_number: Optional[str] = None
    requested_loan_amount: Optional[float] = None
    status: ApplicationStatus
    active_version: Optional[int] = None
    analysis_progress_stage: Optional[AnalysisProgressStage] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
