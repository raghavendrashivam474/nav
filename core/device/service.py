"""Device identity, pairing, and credential lifecycle management service."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from core.contracts.device import (
    AuthenticatedPrincipal,
    DeviceRecord,
    DeviceStatus,
    DeviceType,
    PairingChallenge,
)
from core.device.sqlite_device_repo import SQLiteDeviceRepository
from core.log import get_logger

logger = get_logger(__name__)


class DeviceService:
    """Manages pairing challenges, device registration, authentication and revocation."""

    def __init__(self, repository: SQLiteDeviceRepository | None = None) -> None:
        self._repo = repository or SQLiteDeviceRepository()

    @staticmethod
    def hash_token(raw_token: str) -> str:
        """Produce deterministic SHA-256 hash of credential token."""
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    def create_pairing_challenge(
        self,
        user_id: str,
        expiry_seconds: int = 300,
    ) -> PairingChallenge:
        """Generate a short-lived single-use pairing code (e.g. 8-char hex)."""
        challenge_code = secrets.token_hex(4).upper()
        expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=expiry_seconds)
        ).isoformat()

        challenge = PairingChallenge(
            challenge_code=challenge_code,
            created_by_user_id=user_id,
            expires_at=expires_at,
            used=False,
        )
        self._repo.save_challenge(challenge)
        logger.info(
            "Pairing challenge created for user %s (expires in %ds)",
            user_id,
            expiry_seconds,
        )
        return challenge

    def claim_pairing_challenge(
        self,
        challenge_code: str,
        device_name: str,
        device_type: DeviceType,
        public_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[DeviceRecord, str]:
        """Claim a pairing challenge and issue new device credentials."""
        challenge = self._repo.get_challenge(challenge_code.strip().upper())
        if challenge is None:
            raise ValueError("Invalid pairing challenge code.")
        if challenge.used:
            raise ValueError("Pairing challenge code has already been used.")

        # Check expiration
        now = datetime.now(timezone.utc)
        exp = datetime.fromisoformat(challenge.expires_at)
        if now > exp:
            raise ValueError("Pairing challenge code has expired.")

        # Mark used atomically
        if not self._repo.mark_challenge_used(challenge.challenge_code):
            raise ValueError("Pairing challenge was claimed concurrently.")

        # Issue credentials
        device_id = f"dev_{device_type.value[:3]}_{uuid.uuid4().hex[:12]}"
        raw_token = f"nav_tok_{secrets.token_urlsafe(32)}"
        token_hash = self.hash_token(raw_token)
        iso_now = now.isoformat()

        record = DeviceRecord(
            device_id=device_id,
            user_id=challenge.created_by_user_id,
            device_name=device_name.strip() or f"{device_type.value.capitalize()} Node",
            device_type=device_type,
            status=DeviceStatus.ACTIVE,
            created_at=iso_now,
            last_seen_at=iso_now,
            token_hash=token_hash,
            public_key=public_key,
            metadata=metadata or {},
        )
        self._repo.save_device(record)
        logger.info(
            "Device successfully registered: %s (user=%s)",
            device_id,
            challenge.created_by_user_id,
        )
        return record, raw_token

    def authenticate_token(self, raw_token: str) -> AuthenticatedPrincipal | None:
        """Validate bearer token against registered devices."""
        if not raw_token:
            return None

        token_hash = self.hash_token(raw_token)
        device = self._repo.get_device_by_token_hash(token_hash)
        if device is None:
            return None

        if device.status != DeviceStatus.ACTIVE:
            logger.warning(
                "Authentication rejected: device %s is %s",
                device.device_id,
                device.status.value,
            )
            return None

        self._repo.touch_device(device.device_id)
        return AuthenticatedPrincipal(
            user_id=device.user_id,
            device_id=device.device_id,
            device_type=device.device_type,
            is_authenticated=True,
        )

    def revoke_device(self, device_id: str) -> bool:
        """Instantly revoke authorization for a device node."""
        ok = self._repo.update_status(device_id, DeviceStatus.REVOKED)
        if ok:
            logger.warning("Device revoked: %s", device_id)
        return ok

    def list_devices(self, user_id: str | None = None) -> list[DeviceRecord]:
        return self._repo.list_devices(user_id=user_id)

    def get_device(self, device_id: str) -> DeviceRecord | None:
        return self._repo.get_device(device_id)
