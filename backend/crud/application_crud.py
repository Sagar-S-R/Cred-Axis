"""CRUD operations for Application model."""
from __future__ import annotations

import uuid
from typing import List, Optional, Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.application import Application, AnalysisProgressStage, ApplicationStatus
from schemas.application import ApplicationCreate


async def create_application(db: AsyncSession, data: ApplicationCreate) -> Application:
    """Persist a new application and return it."""
    app_id = uuid.uuid4()
    app = Application(
        application_id=app_id,
        company_name=data.company_name,
        created_by=data.created_by,
        pan_number=data.pan_number,
        contact_email=data.contact_email,
        requested_loan_amount=data.requested_loan_amount,
        loan_purpose=data.loan_purpose,
        document_paths=data.document_paths,
        thread_id=str(app_id),  # thread_id == application_id
        status=ApplicationStatus.INITIALIZED,
    )
    db.add(app)
    await db.flush()
    await db.refresh(app)
    return app


async def get_application(
    db: AsyncSession, application_id: uuid.UUID
) -> Optional[Application]:
    result = await db.execute(
        select(Application).where(Application.application_id == application_id)
    )
    return result.scalar_one_or_none()


async def get_application_or_404(
    db: AsyncSession, application_id: uuid.UUID
) -> Application:
    from fastapi import HTTPException
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail=f"Application {application_id} not found")
    return app


async def list_applications(
    db: AsyncSession, skip: int = 0, limit: int = 50
) -> Sequence[Application]:
    result = await db.execute(
        select(Application).order_by(Application.created_at.desc()).offset(skip).limit(limit)
    )
    return result.scalars().all()


async def update_application_status(
    db: AsyncSession,
    application_id: uuid.UUID,
    status: ApplicationStatus,
    active_version: Optional[int] = None,
    progress_stage: Optional[AnalysisProgressStage] = None,
    hitl_reason: Optional[str] = None,
) -> Optional[Application]:
    values: dict = {"status": status}
    if active_version is not None:
        values["active_version"] = active_version
    if progress_stage is not None:
        values["analysis_progress_stage"] = progress_stage
    if hitl_reason is not None:
        values["hitl_reason"] = hitl_reason

    await db.execute(
        update(Application)
        .where(Application.application_id == application_id)
        .values(**values)
    )
    await db.flush()
    return await get_application(db, application_id)


async def set_active_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> Optional[Application]:
    await db.execute(
        update(Application)
        .where(Application.application_id == application_id)
        .values(active_version=version_number)
    )
    await db.flush()
    return await get_application(db, application_id)
