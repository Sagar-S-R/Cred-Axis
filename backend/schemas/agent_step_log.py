"""Pydantic schemas for AgentStepLog."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class AgentStepLogCreate(BaseModel):
    application_id: uuid.UUID
    version_number: Optional[int] = None
    agent_name: str
    input_snapshot: Optional[dict] = None
    output_snapshot: Optional[dict] = None
    confidence_score: Optional[float] = None
    requires_human: bool = False
    execution_time_ms: Optional[int] = None
    error_message: Optional[str] = None


class AgentStepLogResponse(BaseModel):
    step_id: uuid.UUID
    application_id: uuid.UUID
    version_number: Optional[int] = None
    agent_name: str
    input_snapshot: Optional[dict] = None
    output_snapshot: Optional[dict] = None
    confidence_score: Optional[float] = None
    requires_human: bool
    execution_time_ms: Optional[int] = None
    error_message: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
