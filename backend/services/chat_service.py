"""Chat Service — handles officer-to-system control-mode messaging."""
from __future__ import annotations

import uuid
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from crud import get_application_or_404
from crud.chat_crud import (
    create_chat_message,
    create_system_message,
    list_chat_messages,
)
from models.chat_message import ChatRole
from schemas.chat_message import (
    ChatMessageCreate,
    ChatMessageResponse,
    SendChatRequest,
)
from schemas.decision_version import DecisionVersionResponse
from services.version_service import service_run_control_mode
from utils.audit_logger import audit_log
from utils.logger import get_logger

logger = get_logger(__name__)


async def service_send_chat(
    db: AsyncSession,
    application_id: uuid.UUID,
    request: SendChatRequest,
) -> dict:
    """
    1. Persist officer message.
    2. Convert message to modification object.
    3. Trigger control mode.
    4. Persist system response.
    5. Return new version + messages.
    """
    await get_application_or_404(db, application_id)

    # Persist officer message
    await create_chat_message(
        db,
        application_id,
        ChatMessageCreate(content=request.message, role=ChatRole.OFFICER),
    )
    await db.commit()

    # Build a structured modification object from the free-text message
    # (In production the agentic control_interpreter_node does this;
    #  here we pass "message" as the modification context.)
    modification = {"officer_instruction": request.message}

    audit_log(
        application_id=str(application_id),
        action="CHAT_MESSAGE_RECEIVED",
        context={"message_preview": request.message[:100]},
    )

    # Trigger control-mode analysis
    new_version: DecisionVersionResponse = await service_run_control_mode(
        db, application_id, modification, created_by="officer_chat"
    )

    # Persist system acknowledgement
    system_msg = await create_system_message(
        db,
        application_id,
        content=(
            f"Control modification applied. "
            f"New version v{new_version.version_number} created. "
            f"Risk score: {new_version.risk_score:.4f}, "
            f"Grade: {new_version.risk_grade}."
        ),
    )
    await db.commit()

    return {
        "new_version": new_version,
        "system_message": ChatMessageResponse.model_validate(system_msg),
    }


async def service_get_chat_history(
    db: AsyncSession, application_id: uuid.UUID
) -> List[ChatMessageResponse]:
    await get_application_or_404(db, application_id)
    messages = await list_chat_messages(db, application_id)
    return [ChatMessageResponse.model_validate(m) for m in messages]
