"""CRUD for AgentStepLog."""
from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.agent_step_log import AgentStepLog
from schemas.agent_step_log import AgentStepLogCreate


async def create_step_log(db: AsyncSession, data: AgentStepLogCreate) -> AgentStepLog:
    log = AgentStepLog(
        application_id=data.application_id,
        version_number=data.version_number,
        agent_name=data.agent_name,
        input_snapshot=data.input_snapshot,
        output_snapshot=data.output_snapshot,
        confidence_score=data.confidence_score,
        requires_human=data.requires_human,
        execution_time_ms=data.execution_time_ms,
        error_message=data.error_message,
    )
    db.add(log)
    await db.flush()
    await db.refresh(log)
    return log


async def list_step_logs(
    db: AsyncSession, application_id: uuid.UUID
) -> Sequence[AgentStepLog]:
    result = await db.execute(
        select(AgentStepLog)
        .where(AgentStepLog.application_id == application_id)
        .order_by(AgentStepLog.created_at.asc())
    )
    return result.scalars().all()
