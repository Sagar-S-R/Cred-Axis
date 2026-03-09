"""Pydantic schemas for ChatMessage."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from models.chat_message import ChatRole


class ChatMessageCreate(BaseModel):
    content: str = Field(..., min_length=1)
    role: ChatRole = ChatRole.OFFICER


class ChatMessageResponse(BaseModel):
    message_id: uuid.UUID
    application_id: uuid.UUID
    role: ChatRole
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SendChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Officer's message / instruction")
