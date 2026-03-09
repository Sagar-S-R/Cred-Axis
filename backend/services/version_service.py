"""
Version Service — manages decision version lifecycle.

Rules:
* Versions are never deleted.
* active_version only changes on approval.
* All writes are transactional.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.redis_client import application_lock
from crud import (
    get_application_or_404,
    list_versions,
    update_application_status,
)
from crud.version_crud import (
    approve_version as _approve,
    reject_version as _reject,
    get_version,
    get_next_version_number,
    create_version,
)
from crud.risk_feature_crud import bulk_create_risk_features
from crud.agent_step_crud import create_step_log
from models.application import ApplicationStatus
from models.decision_version import VersionStatus
from schemas.agent_step_log import AgentStepLogCreate
from schemas.decision_version import DecisionVersionCreate, DecisionVersionResponse, VersionActionResponse
from utils.audit_logger import audit_log
from utils.logger import get_logger

logger = get_logger(__name__)


async def service_list_versions(
    db: AsyncSession, application_id: uuid.UUID
) -> list[DecisionVersionResponse]:
    await get_application_or_404(db, application_id)
    versions = await list_versions(db, application_id)
    return [DecisionVersionResponse.model_validate(v) for v in versions]


async def service_approve_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> VersionActionResponse:
    """
    Approve a version atomically:
    1. Mark version APPROVED.
    2. Set application.active_version = version_number.
    3. Update application.status = APPROVED.
    """
    async with application_lock(str(application_id)):
        app = await get_application_or_404(db, application_id)
        version = await get_version(db, application_id, version_number)

        if not version:
            raise HTTPException(
                status_code=404,
                detail=f"Version {version_number} not found for application {application_id}",
            )
        if version.status == VersionStatus.REJECTED:
            raise HTTPException(
                status_code=400,
                detail=f"Version {version_number} is already rejected and cannot be approved.",
            )

        version = await _approve(db, application_id, version_number)
        await update_application_status(
            db,
            application_id,
            ApplicationStatus.APPROVED,
            active_version=version_number,
        )
        await db.commit()

    audit_log(
        application_id=str(application_id),
        action="VERSION_APPROVED",
        context={"version_number": version_number},
    )
    logger.info(f"Version {version_number} APPROVED for {application_id}")

    return VersionActionResponse(
        version_id=version.version_id,
        version_number=version.version_number,
        status=VersionStatus.APPROVED,
        message=f"Version {version_number} approved. Application status updated to APPROVED.",
    )


async def service_reject_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> VersionActionResponse:
    """Reject a version (does not delete it)."""
    await get_application_or_404(db, application_id)
    version = await get_version(db, application_id, version_number)

    if not version:
        raise HTTPException(
            status_code=404,
            detail=f"Version {version_number} not found.",
        )
    if version.status == VersionStatus.APPROVED:
        raise HTTPException(
            status_code=400,
            detail="Approved versions cannot be rejected.",
        )

    version = await _reject(db, application_id, version_number)
    await update_application_status(db, application_id, ApplicationStatus.REJECTED)
    await db.commit()

    audit_log(
        application_id=str(application_id),
        action="VERSION_REJECTED",
        context={"version_number": version_number},
    )
    logger.info(f"Version {version_number} REJECTED for {application_id}")

    return VersionActionResponse(
        version_id=version.version_id,
        version_number=version.version_number,
        status=VersionStatus.REJECTED,
        message=f"Version {version_number} rejected.",
    )


async def service_run_control_mode(
    db: AsyncSession,
    application_id: uuid.UUID,
    modification: dict,
    created_by: str = "officer",
) -> DecisionVersionResponse:
    """
    Handle control-mode execution:
    1. Lock application.
    2. Call agent_executor.run_control().
    3. Persist new version.
    4. Return new version.
    """
    from agentic.executor import agent_executor

    async with application_lock(str(application_id)):
        app = await get_application_or_404(db, application_id)

        if app.status == ApplicationStatus.PROCESSING:
            raise HTTPException(
                status_code=409,
                detail="Analysis is still running. Please wait.",
            )

        await update_application_status(
            db, application_id, ApplicationStatus.PROCESSING
        )
        await db.commit()

        try:
            result = await agent_executor.run_control(
                str(application_id), modification
            )

            if result.get("requires_human"):
                await update_application_status(
                    db,
                    application_id,
                    ApplicationStatus.AWAITING_HITL,
                    hitl_reason=result.get("human_reason"),
                )
                await db.commit()
                raise HTTPException(
                    status_code=202,
                    detail="Control mode triggered HITL interrupt.",
                )

            # Get parent version
            current_app = await get_application_or_404(db, application_id)
            parent_version = current_app.active_version

            version_num = await get_next_version_number(db, application_id)
            version = await create_version(
                db,
                DecisionVersionCreate(
                    application_id=application_id,
                    version_number=version_num,
                    parent_version=parent_version,
                    modified_features=modification,
                    risk_score=result["risk_output"].get("risk_score"),
                    interest_rate=result["risk_output"].get("interest_rate"),
                    approved_limit=result["risk_output"].get("approved_limit"),
                    risk_grade=result["risk_output"].get("grade"),
                    full_risk_output={
                        **(result.get("risk_output") or {}),
                        "cam_summary": result.get("cam_summary") or {},
                        "external_intel": result.get("external_intel") or {},
                    },
                    feature_snapshot=result.get("structured_features"),
                    created_by=created_by,
                ),
            )

            if result.get("structured_features"):
                await bulk_create_risk_features(
                    db, application_id, version_num, result["structured_features"]
                )

            await create_step_log(
                db,
                AgentStepLogCreate(
                    application_id=application_id,
                    version_number=version_num,
                    agent_name="control_graph",
                    input_snapshot=modification,
                    output_snapshot=result,
                    requires_human=False,
                ),
            )

            await update_application_status(
                db, application_id, ApplicationStatus.SCORED
            )
            await db.commit()

            audit_log(
                application_id=str(application_id),
                action="CONTROL_MODE_VERSION_CREATED",
                context={
                    "version_number": version_num,
                    "parent_version": parent_version,
                    "modification": modification,
                },
            )
            return DecisionVersionResponse.model_validate(version)

        except HTTPException:
            raise
        except Exception as exc:
            await update_application_status(
                db, application_id, ApplicationStatus.FAILED
            )
            await db.commit()
            logger.exception(f"Control mode failed for {application_id}: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))
