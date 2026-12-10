"""Conversation message exchange schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=16384, description="User utterance or prompt")
    stream: bool = Field(default=True, description="Whether to stream response tokens via SSE")


class MessageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    created_at: datetime
    device_id: str | None = Field(default=None, description="Originating node/device ID or 'nav_core'")


class MessageListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    messages: list[MessageResponse]
    total: int
