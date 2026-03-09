"""HITL (Human-in-the-Loop) Service."""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.redis_client import application_lock, cache_thread_state
from crud import get_application_or_404, update_application_status
from crud.agent_step_crud import create_step_log
from crud.version_crud import (
    create_version,
    get_next_version_number,
)
from crud.risk_feature_crud import bulk_create_risk_features
from models.application import AnalysisProgressStage, ApplicationStatus
from schemas.agent_step_log import AgentStepLogCreate
from schemas.decision_version import DecisionVersionCreate, DecisionVersionResponse
from utils.audit_logger import audit_log
from utils.logger import get_logger

logger = get_logger(__name__)


async def service_resume_hitl(
    db: AsyncSession,
    application_id: uuid.UUID,
    correction_payload: dict,
) -> DecisionVersionResponse:
    """
    Resume execution after HITL interrupt.
    Passes correction_payload to agent_executor.resume().
    Persists the resulting version.
    """
    from agentic.executor import agent_executor

    async with application_lock(str(application_id)):
        app = await get_application_or_404(db, application_id)

        if app.status != ApplicationStatus.AWAITING_HITL:
            raise HTTPException(
                status_code=400,
                detail=f"Application is not awaiting HITL. Current status: {app.status}",
            )

        await update_application_status(
            db,
            application_id,
            ApplicationStatus.PROCESSING,
            progress_stage=AnalysisProgressStage.EXTRACTION,
        )
        await db.commit()

        try:
            result = await agent_executor.resume(str(application_id), correction_payload)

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
                    detail="Resume triggered another HITL interrupt.",
                )

            current_app = await get_application_or_404(db, application_id)
            parent_version = current_app.active_version

            version_num = await get_next_version_number(db, application_id)
            version = await create_version(
                db,
                DecisionVersionCreate(
                    application_id=application_id,
                    version_number=version_num,
                    parent_version=parent_version,
                    modified_features=correction_payload,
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
                    created_by="hitl_resume",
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
                    agent_name="resume_node",
                    input_snapshot=correction_payload,
                    output_snapshot=result,
                    requires_human=False,
                ),
            )

            await update_application_status(
                db,
                application_id,
                ApplicationStatus.SCORED,
                active_version=version_num,
                progress_stage=AnalysisProgressStage.COMPLETE,
                hitl_reason=None,
            )
            await cache_thread_state(str(application_id), result)
            await db.commit()

            audit_log(
                application_id=str(application_id),
                action="HITL_RESUMED",
                context={"new_version": version_num},
            )
            return DecisionVersionResponse.model_validate(version)

        except HTTPException:
            raise
        except Exception as exc:
            await update_application_status(
                db, application_id, ApplicationStatus.FAILED
            )
            await db.commit()
            logger.exception(f"HITL resume failed for {application_id}: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))
