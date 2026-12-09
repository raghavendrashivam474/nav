"""Contracts for device identity, lifecycle, pairing, and revocation."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class DeviceType(str, Enum):
    DESKTOP = "desktop"
    ANDROID = "android"
    WEB_DEV = "web_dev"
    SYSTEM = "system"


class DeviceStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    REVOKED = "revoked"


@dataclass(frozen=True)
class DeviceRecord:
    device_id: str
    user_id: str
    device_name: str
    device_type: DeviceType
    status: DeviceStatus
    created_at: str
    last_seen_at: str
    token_hash: str
    public_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PairingChallenge:
    challenge_code: str
    created_by_user_id: str
    expires_at: str
    used: bool = False
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: str
    device_id: str | None = None
    device_type: DeviceType = DeviceType.WEB_DEV
    is_authenticated: bool = True
