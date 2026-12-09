"""Pydantic schemas for device pairing and identity endpoints."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from core.contracts.device import DeviceStatus, DeviceType


class CreatePairingChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expiry_seconds: int = Field(default=300, ge=30, le=3600)


class PairingChallengeResponse(BaseModel):
    challenge_code: str
    user_id: str
    expires_at: str
    created_at: str


class ClaimPairingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_code: str = Field(..., min_length=4, max_length=32)
    device_name: str = Field(..., min_length=1, max_length=100)
    device_type: DeviceType = Field(default=DeviceType.DESKTOP)
    public_key: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ClaimPairingResponse(BaseModel):
    device_id: str
    user_id: str
    device_name: str
    device_type: DeviceType
    status: DeviceStatus
    token: str
    created_at: str


class DeviceResponse(BaseModel):
    device_id: str
    user_id: str
    device_name: str
    device_type: DeviceType
    status: DeviceStatus
    created_at: str
    last_seen_at: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class DeviceListResponse(BaseModel):
    devices: list[DeviceResponse]
    total: int
