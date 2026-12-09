"""SQLite-backed persistent device and pairing repository.
Follows thread-safe connection patterns with deterministic resource release.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from core.contracts.device import (
    DeviceRecord,
    DeviceStatus,
    DeviceType,
    PairingChallenge,
)
from core.log import get_logger

logger = get_logger(__name__)


class SQLiteDeviceRepository:
    """Thread-safe persistent storage for authorized devices and pairing challenges."""

    def __init__(self, db_path: str | Path = "data/nav_devices.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self._db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create tables idempotently."""
        with self._get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS devices (
                    device_id     TEXT PRIMARY KEY,
                    user_id       TEXT NOT NULL,
                    device_name   TEXT NOT NULL,
                    device_type   TEXT NOT NULL,
                    status        TEXT NOT NULL,
                    created_at    TEXT NOT NULL,
                    last_seen_at  TEXT NOT NULL,
                    token_hash    TEXT NOT NULL,
                    public_key    TEXT,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_devices_user ON devices(user_id);
                CREATE INDEX IF NOT EXISTS idx_devices_token ON devices(token_hash);

                CREATE TABLE IF NOT EXISTS pairing_challenges (
                    challenge_code      TEXT PRIMARY KEY,
                    created_by_user_id  TEXT NOT NULL,
                    expires_at          TEXT NOT NULL,
                    used                INTEGER NOT NULL DEFAULT 0,
                    created_at          TEXT NOT NULL
                );
                """
            )
            conn.commit()

    # --- Pairing Challenges -------------------------------------------
    def save_challenge(self, challenge: PairingChallenge) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO pairing_challenges (
                    challenge_code, created_by_user_id, expires_at, used, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    challenge.challenge_code,
                    challenge.created_by_user_id,
                    challenge.expires_at,
                    1 if challenge.used else 0,
                    challenge.created_at,
                ),
            )
            conn.commit()

    def get_challenge(self, challenge_code: str) -> PairingChallenge | None:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM pairing_challenges WHERE challenge_code = ?",
                (challenge_code,),
            ).fetchone()
            if row is None:
                return None
            return PairingChallenge(
                challenge_code=row["challenge_code"],
                created_by_user_id=row["created_by_user_id"],
                expires_at=row["expires_at"],
                used=bool(row["used"]),
                created_at=row["created_at"],
            )

    def mark_challenge_used(self, challenge_code: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "UPDATE pairing_challenges SET used = 1 WHERE challenge_code = ? AND used = 0",
                (challenge_code,),
            )
            conn.commit()
            return cursor.rowcount > 0

    # --- Devices ------------------------------------------------------
    def save_device(self, device: DeviceRecord) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO devices (
                    device_id, user_id, device_name, device_type, status,
                    created_at, last_seen_at, token_hash, public_key, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    user_id = excluded.user_id,
                    device_name = excluded.device_name,
                    device_type = excluded.device_type,
                    status = excluded.status,
                    last_seen_at = excluded.last_seen_at,
                    token_hash = excluded.token_hash,
                    public_key = excluded.public_key,
                    metadata_json = excluded.metadata_json
                """,
                (
                    device.device_id,
                    device.user_id,
                    device.device_name,
                    device.device_type.value,
                    device.status.value,
                    device.created_at,
                    device.last_seen_at,
                    device.token_hash,
                    device.public_key,
                    json.dumps(device.metadata),
                ),
            )
            conn.commit()

    def get_device(self, device_id: str) -> DeviceRecord | None:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM devices WHERE device_id = ?",
                (device_id,),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_device(row)

    def get_device_by_token_hash(self, token_hash: str) -> DeviceRecord | None:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM devices WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_device(row)

    def list_devices(self, user_id: str | None = None) -> list[DeviceRecord]:
        with self._get_connection() as conn:
            if user_id:
                rows = conn.execute(
                    "SELECT * FROM devices WHERE user_id = ? ORDER BY created_at DESC",
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM devices ORDER BY created_at DESC"
                ).fetchall()
            return [self._row_to_device(r) for r in rows]

    def update_status(self, device_id: str, status: DeviceStatus) -> bool:
        with self._get_connection() as conn:
            now = datetime.now(timezone.utc).isoformat()
            cursor = conn.execute(
                "UPDATE devices SET status = ?, last_seen_at = ? WHERE device_id = ?",
                (status.value, now, device_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def touch_device(self, device_id: str) -> None:
        with self._get_connection() as conn:
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                "UPDATE devices SET last_seen_at = ? WHERE device_id = ?",
                (now, device_id),
            )
            conn.commit()

    @staticmethod
    def _row_to_device(row: sqlite3.Row) -> DeviceRecord:
        return DeviceRecord(
            device_id=row["device_id"],
            user_id=row["user_id"],
            device_name=row["device_name"],
            device_type=DeviceType(row["device_type"]),
            status=DeviceStatus(row["status"]),
            created_at=row["created_at"],
            last_seen_at=row["last_seen_at"],
            token_hash=row["token_hash"],
            public_key=row["public_key"],
            metadata=json.loads(row["metadata_json"]),
        )
