"""Session lifecycle request and response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str | None = Field(default=None, max_length=64, description="Optional client user ID")
    title: str | None = Field(default=None, max_length=128, description="Optional session title")


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., max_length=64)
    user_id: str = Field(..., max_length=64)
    title: str
    status: str
    created_at: datetime
    last_activity_at: datetime
    turns_count: int = Field(default=0, ge=0)


class SessionListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sessions: list[SessionResponse]
