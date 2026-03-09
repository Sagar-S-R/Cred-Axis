"""
Application Service — orchestrates application lifecycle.

Rules:
* No direct DB calls outside of CRUD functions.
* No agent logic implementation.
* Manages locking, transactions, idempotency.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.redis_client import application_lock, cache_thread_state
from crud import (
    create_application,
    get_application_or_404,
    list_applications,
    update_application_status,
)
from crud.agent_step_crud import create_step_log
from crud.version_crud import (
    create_version,
    get_next_version_number,
)
from crud.risk_feature_crud import bulk_create_risk_features
from models.application import AnalysisProgressStage, ApplicationStatus
from schemas.application import ApplicationCreate, ApplicationResponse
from schemas.agent_step_log import AgentStepLogCreate
from schemas.decision_version import DecisionVersionCreate, DecisionVersionResponse
from utils.audit_logger import audit_log
from utils.logger import get_logger

logger = get_logger(__name__)


async def service_create_application(
    db: AsyncSession, data: ApplicationCreate
) -> ApplicationResponse:
    """Create and persist a new loan application."""
    app = await create_application(db, data)
    await db.commit()
    await db.refresh(app)

    audit_log(
        application_id=str(app.application_id),
        action="APPLICATION_CREATED",
        context={"company_name": app.company_name, "created_by": app.created_by},
    )
    logger.info(f"Application {app.application_id} created for '{app.company_name}'")
    return ApplicationResponse.model_validate(app)


async def service_get_application(
    db: AsyncSession, application_id: uuid.UUID
) -> ApplicationResponse:
    app = await get_application_or_404(db, application_id)
    return ApplicationResponse.model_validate(app)


async def service_list_applications(
    db: AsyncSession, skip: int = 0, limit: int = 50
):
    apps = await list_applications(db, skip=skip, limit=limit)
    return [ApplicationResponse.model_validate(a) for a in apps]


async def service_start_analysis(
    db: AsyncSession,
    application_id: uuid.UUID,
    background_tasks: BackgroundTasks,
) -> dict:
    """
    Trigger the initial full agentic analysis as a background task.
    Enforces idempotency — only INITIALIZED applications may start.
    """
    app = await get_application_or_404(db, application_id)

    # Idempotency guard
    if app.status not in (ApplicationStatus.INITIALIZED, ApplicationStatus.FAILED):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Application is already in '{app.status}' state. "
                "Cannot re-trigger analysis."
            ),
        )

    # Transition immediately so subsequent calls are rejected
    await update_application_status(
        db,
        application_id,
        ApplicationStatus.PROCESSING,
        progress_stage=AnalysisProgressStage.DOCUMENT_DETECTION,
    )
    await db.commit()

    audit_log(application_id=str(application_id), action="ANALYSIS_STARTED")
    background_tasks.add_task(_run_initial_analysis, application_id)

    return {
        "application_id": str(application_id),
        "status": ApplicationStatus.PROCESSING,
        "message": "Analysis started. Poll GET /applications/{id} for status updates.",
    }


async def _run_initial_analysis(application_id: uuid.UUID) -> None:
    """
    Background task: drives the full agentic graph, persists the result.
    Uses a fresh DB session (not the request session which is already closed).
    """
    from core.database import AsyncSessionFactory
    from agentic.executor import agent_executor

    async with AsyncSessionFactory() as db:
        try:
            async with application_lock(str(application_id)):
                logger.info(f"[BG] Running initial analysis for {application_id}")

                # 1. Call agent layer
                result = await agent_executor.run_initial(str(application_id))

                if result.get("requires_human"):
                    await update_application_status(
                        db,
                        application_id,
                        ApplicationStatus.AWAITING_HITL,
                        hitl_reason=result.get("human_reason"),
                    )
                    await db.commit()
                    audit_log(
                        application_id=str(application_id),
                        action="HITL_TRIGGERED",
                        context={"reason": result.get("human_reason")},
                    )
                    return

                # 2. Persist version
                version_num = await get_next_version_number(db, application_id)
                version = await create_version(
                    db,
                    DecisionVersionCreate(
                        application_id=application_id,
                        version_number=version_num,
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
                        created_by="system",
                    ),
                )

                # 3. Persist risk features
                if result.get("structured_features"):
                    await bulk_create_risk_features(
                        db, application_id, version_num, result["structured_features"]
                    )

                # 4. Persist agent flag output in step log
                await create_step_log(
                    db,
                    AgentStepLogCreate(
                        application_id=application_id,
                        version_number=version_num,
                        agent_name="initial_graph",
                        output_snapshot=result,
                        requires_human=False,
                    ),
                )

                # 5. Update application state
                await update_application_status(
                    db,
                    application_id,
                    ApplicationStatus.SCORED,
                    active_version=version_num,
                    progress_stage=AnalysisProgressStage.COMPLETE,
                )
                await db.commit()

                # 6. Cache thread state in Redis
                await cache_thread_state(str(application_id), result)

                audit_log(
                    application_id=str(application_id),
                    action="VERSION_CREATED",
                    context={"version_number": version_num},
                )
                logger.info(f"[BG] Analysis complete for {application_id} → v{version_num}")

        except Exception as exc:
            logger.exception(f"[BG] Analysis FAILED for {application_id}: {exc}")
            async with AsyncSessionFactory() as err_db:
                await update_application_status(
                    err_db,
                    application_id,
                    ApplicationStatus.FAILED,
                    progress_stage=AnalysisProgressStage.FAILED,
                )
                await create_step_log(
                    err_db,
                    AgentStepLogCreate(
                        application_id=application_id,
                        agent_name="initial_graph",
                        output_snapshot=None,
                        requires_human=False,
                        error_message=str(exc),
                    ),
                )
                await err_db.commit()
