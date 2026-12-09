"""SQLite repository for sync outbox and processed delta tracking (ADR-0029)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.contracts.sync import (
    EntityType,
    OperationResult,
    OutboxOperation,
    SyncDeltaItem,
    SyncOperationType,
)


class SQLiteSyncRepository:
    """Thread-safe SQLite storage for edge node outbox and core delta logs."""

    def __init__(self, db_path: str | Path = "data/nav_sync.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _get_connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self._db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create outbox, processed operations, and server deltas tables."""
        with self._get_connection() as conn:
            conn.executescript(
                """
                -- Edge Node Outbox Table
                CREATE TABLE IF NOT EXISTS client_outbox (
                    operation_id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    base_revision INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'PENDING'
                );
                CREATE INDEX IF NOT EXISTS idx_outbox_status_created
                    ON client_outbox(status, created_at ASC);

                -- Private Core Processed Operations (Deduplication log)
                CREATE TABLE IF NOT EXISTS processed_operations (
                    operation_id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_processed_device
                    ON processed_operations(device_id);

                -- Private Core Server Delta Stream
                CREATE TABLE IF NOT EXISTS server_deltas (
                    delta_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    server_timestamp TEXT NOT NULL,
                    origin_device_id TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_deltas_timestamp
                    ON server_deltas(server_timestamp ASC);
                """
            )

    # ------------------------------------------------------------------
    # Edge Outbox Operations
    # ------------------------------------------------------------------

    def enqueue_outbox_operation(self, op: OutboxOperation) -> None:
        """Enqueue an offline mutation on an edge node."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO client_outbox (
                    operation_id, device_id, entity_type, entity_id,
                    operation_type, payload_json, created_at, base_revision, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
                ON CONFLICT(operation_id) DO NOTHING;
                """,
                (
                    op.operation_id,
                    op.device_id,
                    op.entity_type.value,
                    op.entity_id,
                    op.operation_type.value,
                    json.dumps(op.payload),
                    op.created_at.isoformat(),
                    op.base_revision,
                ),
            )

    def get_pending_outbox_operations(self, limit: int = 50) -> list[OutboxOperation]:
        """Fetch pending mutations from local outbox ordered chronologically."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT operation_id, device_id, entity_type, entity_id,
                       operation_type, payload_json, created_at, base_revision
                FROM client_outbox
                WHERE status = 'PENDING'
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

            return [
                OutboxOperation(
                    operation_id=r["operation_id"],
                    device_id=r["device_id"],
                    entity_type=EntityType(r["entity_type"]),
                    entity_id=r["entity_id"],
                    operation_type=SyncOperationType(r["operation_type"]),
                    payload=json.loads(r["payload_json"]),
                    created_at=datetime.fromisoformat(r["created_at"]),
                    base_revision=int(r["base_revision"]),
                )
                for r in rows
            ]

    def mark_outbox_acknowledged(self, operation_ids: list[str]) -> None:
        """Purge or mark acknowledged operations from edge outbox."""
        if not operation_ids:
            return
        placeholders = ",".join("?" for _ in operation_ids)
        with self._get_connection() as conn:
            conn.execute(
                f"DELETE FROM client_outbox WHERE operation_id IN ({placeholders})",
                operation_ids,
            )

    # ------------------------------------------------------------------
    # Private Core Deduplication and Delta Log Operations
    # ------------------------------------------------------------------

    def is_operation_processed(self, operation_id: str) -> bool:
        """Check if an operation was already applied (idempotency guard)."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_operations WHERE operation_id = ?",
                (operation_id,),
            ).fetchone()
            return row is not None

    def record_processed_operation(self, result: OperationResult, op: OutboxOperation) -> None:
        """Record processed operation into Core deduplication log."""
        now = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO processed_operations (
                    operation_id, device_id, entity_type, entity_id, status, applied_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(operation_id) DO NOTHING;
                """,
                (
                    op.operation_id,
                    op.device_id,
                    op.entity_type.value,
                    op.entity_id,
                    result.status.value,
                    now,
                ),
            )

    def record_server_delta(
        self,
        entity_type: EntityType,
        entity_id: str,
        operation_type: SyncOperationType,
        payload: dict[str, Any],
        origin_device_id: str,
        timestamp: datetime | None = None,
    ) -> None:
        """Log a committed mutation for downstream delta fan-out."""
        ts = (timestamp or datetime.now(timezone.utc)).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO server_deltas (
                    entity_type, entity_id, operation_type, payload_json,
                    server_timestamp, origin_device_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    entity_type.value,
                    entity_id,
                    operation_type.value,
                    json.dumps(payload),
                    ts,
                    origin_device_id,
                ),
            )

    def get_deltas_since(
        self,
        since_timestamp: datetime | None,
        exclude_device_id: str | None = None,
        limit: int = 100,
    ) -> list[SyncDeltaItem]:
        """Fetch server deltas that occurred after since_timestamp."""
        query = """
            SELECT entity_type, entity_id, operation_type, payload_json,
                   server_timestamp, origin_device_id
            FROM server_deltas
            WHERE 1=1
        """
        params: list[Any] = []
        if since_timestamp is not None:
            query += " AND server_timestamp > ?"
            params.append(since_timestamp.isoformat())

        if exclude_device_id is not None:
            query += " AND origin_device_id != ?"
            params.append(exclude_device_id)

        query += " ORDER BY server_timestamp ASC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                SyncDeltaItem(
                    entity_type=EntityType(r["entity_type"]),
                    entity_id=r["entity_id"],
                    operation_type=SyncOperationType(r["operation_type"]),
                    payload=json.loads(r["payload_json"]),
                    server_timestamp=datetime.fromisoformat(r["server_timestamp"]),
                    origin_device_id=r["origin_device_id"],
                )
                for r in rows
            ]
