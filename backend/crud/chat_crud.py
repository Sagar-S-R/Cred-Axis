"""CRUD for ChatMessage."""
from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.chat_message import ChatMessage, ChatRole
from schemas.chat_message import ChatMessageCreate


async def create_chat_message(
    db: AsyncSession, application_id: uuid.UUID, data: ChatMessageCreate
) -> ChatMessage:
    msg = ChatMessage(
        application_id=application_id,
        role=data.role,
        content=data.content,
    )
    db.add(msg)
    await db.flush()
    await db.refresh(msg)
    return msg


async def create_system_message(
    db: AsyncSession, application_id: uuid.UUID, content: str
) -> ChatMessage:
    msg = ChatMessage(
        application_id=application_id,
        role=ChatRole.SYSTEM,
        content=content,
    )
    db.add(msg)
    await db.flush()
    await db.refresh(msg)
    return msg


async def list_chat_messages(
    db: AsyncSession, application_id: uuid.UUID
) -> Sequence[ChatMessage]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.application_id == application_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return result.scalars().all()
