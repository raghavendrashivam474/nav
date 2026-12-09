"""Standardized API error response models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: str = Field(..., description="Error classification or message")
    detail: str | None = Field(None, description="Optional detailed error context")
    status_code: int = Field(..., description="HTTP status code")
