"""
Applications router — all endpoints related to the application lifecycle.
"""
from __future__ import annotations

import uuid
from typing import Any, List

from fastapi import APIRouter, BackgroundTasks, Depends, File, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from crud import update_application_status
from crud.agent_step_crud import list_step_logs
from schemas.agent_step_log import AgentStepLogResponse
from schemas.application import ApplicationCreate, ApplicationResponse
from schemas.chat_message import SendChatRequest
from schemas.decision_version import DecisionVersionResponse, VersionActionResponse
from services import (
    service_create_application,
    service_get_application,
    service_list_applications,
    service_start_analysis,
    service_list_versions,
    service_approve_version,
    service_reject_version,
    service_resume_hitl,
    service_send_chat,
)
from services.chat_service import service_get_chat_history
from schemas.chat_message import ChatMessageResponse
from storage import storage

router = APIRouter(prefix="/applications", tags=["Applications"])


# ─── POST /applications ──────────────────────────────────────────────────────

@router.post("", response_model=ApplicationResponse, status_code=201)
async def create_application(
    data: ApplicationCreate,
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Create a new corporate loan application."""
    return await service_create_application(db, data)


# ─── GET /applications ───────────────────────────────────────────────────────

@router.get("", response_model=list[ApplicationResponse])
async def list_applications(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> list[ApplicationResponse]:
    return await service_list_applications(db, skip=skip, limit=limit)


# ─── GET /applications/{id} ──────────────────────────────────────────────────

@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """Return application metadata + status. Frontend should poll this endpoint."""
    return await service_get_application(db, application_id)


# ─── POST /applications/{id}/start-analysis ──────────────────────────────────

@router.post("/{application_id}/start-analysis", status_code=202)
async def start_analysis(
    application_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Trigger the full initial agentic analysis.
    Runs as a background task — poll GET /applications/{id} for progress.
    """
    return await service_start_analysis(db, application_id, background_tasks)


# ─── GET /applications/{id}/versions ─────────────────────────────────────────

@router.get("/{application_id}/versions", response_model=list[DecisionVersionResponse])
async def list_versions(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[DecisionVersionResponse]:
    return await service_list_versions(db, application_id)


# ─── POST /applications/{id}/versions/{version}/approve ──────────────────────

@router.post(
    "/{application_id}/versions/{version_number}/approve",
    response_model=VersionActionResponse,
)
async def approve_version(
    application_id: uuid.UUID,
    version_number: int,
    db: AsyncSession = Depends(get_db),
) -> VersionActionResponse:
    return await service_approve_version(db, application_id, version_number)


# ─── POST /applications/{id}/versions/{version}/reject ───────────────────────

@router.post(
    "/{application_id}/versions/{version_number}/reject",
    response_model=VersionActionResponse,
)
async def reject_version(
    application_id: uuid.UUID,
    version_number: int,
    db: AsyncSession = Depends(get_db),
) -> VersionActionResponse:
    return await service_reject_version(db, application_id, version_number)


# ─── POST /applications/{id}/chat ────────────────────────────────────────────

@router.post("/{application_id}/chat")
async def send_chat(
    application_id: uuid.UUID,
    request: SendChatRequest,
    db: AsyncSession = Depends(get_db),
) -> Any:
    """
    Officer sends a control instruction via chat.
    Triggers control-mode agent execution and returns the new version.
    """
    return await service_send_chat(db, application_id, request)


@router.get("/{application_id}/chat", response_model=list[ChatMessageResponse])
async def get_chat_history(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[ChatMessageResponse]:
    return await service_get_chat_history(db, application_id)


# ─── GET /applications/{id}/agent-steps ──────────────────────────────────────

@router.get("/{application_id}/agent-steps", response_model=list[AgentStepLogResponse])
async def get_agent_steps(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[AgentStepLogResponse]:
    """Return the execution timeline for the UI."""
    logs = await list_step_logs(db, application_id)
    return [AgentStepLogResponse.model_validate(log) for log in logs]


# ─── POST /applications/{id}/escalate ───────────────────────────────────────

@router.post("/{application_id}/escalate", response_model=ApplicationResponse)
async def escalate_to_hitl(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    """
    Manually escalate a SCORED application for human officer review.
    Sets status → AWAITING_HITL so the ReviewPanel appears in the UI.
    """
    from crud.application_crud import get_application_or_404
    from models.application import ApplicationStatus

    app = await get_application_or_404(db, application_id)
    if app.status not in (
        ApplicationStatus.SCORED,
        ApplicationStatus.UNDER_REVIEW,
    ):
        from fastapi import HTTPException
        raise HTTPException(
            status_code=409,
            detail=f"Cannot escalate application in '{app.status}' state.",
        )

    await update_application_status(
        db,
        application_id,
        ApplicationStatus.AWAITING_HITL,
        hitl_reason="Manually escalated by officer for verification before decision.",
    )
    await db.commit()
    return await service_get_application(db, application_id)


# ─── POST /applications/{id}/resume ──────────────────────────────────────────

@router.post("/{application_id}/resume", response_model=DecisionVersionResponse)
async def resume_hitl(
    application_id: uuid.UUID,
    correction_payload: dict,
    db: AsyncSession = Depends(get_db),
) -> DecisionVersionResponse:
    """Resume execution after a HITL interrupt with a correction payload."""
    return await service_resume_hitl(db, application_id, correction_payload)


# ─── GET /applications/{id}/state (debug) ────────────────────────────────────

@router.get("/{application_id}/state")
async def get_application_state(application_id: uuid.UUID) -> dict:
    """Debug endpoint — returns cached Redis thread state."""
    from core.redis_client import get_thread_state
    state = await get_thread_state(str(application_id))
    return {"application_id": str(application_id), "cached_state": state}


# ─── GET /applications/{id}/report ───────────────────────────────────────────

@router.get("/{application_id}/report")
async def download_report(
    application_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Generate and stream a PDF Credit Assessment Report for the latest version.
    """
    from crud.application_crud import get_application_or_404
    from crud.version_crud import list_versions
    from services.report_service import generate_pdf_report

    app = await get_application_or_404(db, application_id)
    versions = await list_versions(db, application_id)
    if not versions:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="No versions found for this application.")

    latest = sorted(versions, key=lambda v: v.version_number, reverse=True)[0]
    company_slug = (app.company_name or "report").replace(" ", "_")

    pdf_bytes = await generate_pdf_report(app, latest)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="CredAxis_{company_slug}_v{latest.version_number}.pdf"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


# ─── POST /applications/{id}/upload-documents ────────────────────────────────

@router.post("/{application_id}/upload-documents")
async def upload_documents(
    application_id: uuid.UUID,
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Upload one or more documents (PDF, images) for an application.
    Stores files via the configured storage backend and records paths on the application.
    """
    from crud import get_application_or_404
    app = await get_application_or_404(db, application_id)

    saved_paths: list[str] = list(app.document_paths or [])

    for f in files:
        data = await f.read()
        path = await storage.save_document(str(application_id), f.filename or "unknown", data)
        saved_paths.append(path)

    # Update the application record with the new document paths
    from sqlalchemy import update
    from models.application import Application
    await db.execute(
        update(Application)
        .where(Application.application_id == application_id)
        .values(document_paths=saved_paths)
    )
    await db.commit()

    return {
        "application_id": str(application_id),
        "uploaded_count": len(files),
        "total_documents": len(saved_paths),
        "paths": saved_paths,
    }
