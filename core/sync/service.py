"""Synchronization engine orchestrating outbox reconciliation and delta distribution (ADR-0029)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from core.context.sqlite_store import SQLiteContextStore
from core.contracts.context import CurrentFocus, Project
from core.contracts.device import AuthenticatedPrincipal, DeviceStatus
from core.contracts.ledger import LedgerSessionRecord, TurnRecord, TurnStatus
from core.contracts.memory import MemoryRecord
from core.contracts.sync import (
    EntityType,
    OperationResult,
    OperationStatus,
    OutboxOperation,
    SyncBatchRequest,
    SyncDeltaPackage,
    SyncOperationType,
)
from core.device.service import DeviceService
from core.ledger.sqlite_ledger_repo import SQLiteLedgerRepository
from core.sync.sqlite_sync_repo import SQLiteSyncRepository

logger = logging.getLogger("NAV.SyncEngine")


class SyncService:
    """Orchestrates edge outbox ingestion, conflict resolution, and server delta fan-out."""

    def __init__(
        self,
        sync_repo: SQLiteSyncRepository,
        ledger_repo: SQLiteLedgerRepository,
        context_store: SQLiteContextStore,
        memory_service: Any,
        device_service: DeviceService,
    ) -> None:
        self._sync_repo = sync_repo
        self._ledger_repo = ledger_repo
        self._context_store = context_store
        self._memory_service = memory_service
        self._device_service = device_service

    def reconcile_batch(
        self,
        batch: SyncBatchRequest,
        principal: AuthenticatedPrincipal,
    ) -> SyncDeltaPackage:
        """Process an inbound outbox batch from an authenticated edge device."""
        if not principal.device_id:
            raise PermissionError("Synchronization requires an authenticated device principal.")

        # 1. Enforce device status check
        device = self._device_service.get_device(principal.device_id)
        if device is None or device.status != DeviceStatus.ACTIVE:
            raise PermissionError(
                f"Device '{principal.device_id}' is not active or has been revoked."
            )

        now = datetime.now(timezone.utc)
        acknowledged_ids: list[str] = []
        results: list[OperationResult] = []

        # 2. Process each mutation idempotently
        for op in batch.operations:
            op_result = self._process_single_operation(op, principal.user_id)
            results.append(op_result)
            if op_result.status in (
                OperationStatus.APPLIED,
                OperationStatus.DUPLICATE,
                OperationStatus.CONFLICT_RESOLVED,
            ):
                acknowledged_ids.append(op.operation_id)

        # 3. Fetch server deltas that occurred since device's last known sync timestamp
        inbound_deltas = self._sync_repo.get_deltas_since(
            since_timestamp=batch.last_sync_timestamp,
            exclude_device_id=batch.device_id,
        )

        return SyncDeltaPackage(
            server_timestamp=now,
            acknowledged_ids=acknowledged_ids,
            results=results,
            inbound_deltas=inbound_deltas,
        )

    def _process_single_operation(
        self,
        op: OutboxOperation,
        user_id: str,
    ) -> OperationResult:
        """Idempotently apply an outbox mutation according to domain conflict policy."""
        # Idempotency check: duplicate submissions return DUPLICATE
        if self._sync_repo.is_operation_processed(op.operation_id):
            return OperationResult(
                operation_id=op.operation_id,
                status=OperationStatus.DUPLICATE,
                message="Operation already processed.",
            )

        try:
            # Domain: Conversation Turns (Append-Only)
            if (
                op.entity_type == EntityType.TURN
                and op.operation_type == SyncOperationType.APPEND_TURN
            ):
                sess_id = str(op.payload["session_id"])
                # Ensure parent session exists to satisfy foreign key integrity
                if self._ledger_repo.get_session(sess_id) is None:
                    turn_dt = datetime.fromisoformat(op.payload["created_at"])
                    self._ledger_repo.upsert_session(
                        LedgerSessionRecord(
                            session_id=sess_id,
                            user_id=user_id,
                            title=f"Session {sess_id[-4:]}",
                            status="active",
                            created_at=turn_dt,
                            last_activity_at=turn_dt,
                        )
                    )
                turn = TurnRecord(
                    turn_id=op.entity_id,
                    session_id=sess_id,
                    role=str(op.payload["role"]),
                    content=str(op.payload["content"]),
                    created_at=datetime.fromisoformat(op.payload["created_at"]),
                    device_id=op.device_id,
                    status=TurnStatus(op.payload.get("status", TurnStatus.COMPLETED.value)),
                )
                self._ledger_repo.append_turn(turn)

            # Domain: Conversation Sessions
            elif op.entity_type == EntityType.SESSION:
                if op.operation_type == SyncOperationType.UPSERT_SESSION:
                    sess = LedgerSessionRecord(
                        session_id=op.entity_id,
                        user_id=user_id,
                        title=str(op.payload.get("title", f"Session {op.entity_id[-4:]}")),
                        status=str(op.payload.get("status", "active")),
                        created_at=datetime.fromisoformat(op.payload["created_at"]),
                        last_activity_at=datetime.fromisoformat(op.payload["last_activity_at"]),
                        metadata=dict(op.payload.get("metadata", {})),
                    )
                    self._ledger_repo.upsert_session(sess)
                elif op.operation_type == SyncOperationType.DELETE_SESSION:
                    self._ledger_repo.delete_session(op.entity_id)

            # Domain: Semantic Memories
            elif op.entity_type == EntityType.MEMORY:
                if op.operation_type == SyncOperationType.UPSERT_MEMORY:
                    mem = MemoryRecord(
                        key=op.entity_id,
                        value=op.payload["value"],
                        tags=list(op.payload.get("tags", [])),
                        metadata=dict(op.payload.get("metadata", {})),
                    )
                    self._memory_service.store(mem)
                elif op.operation_type == SyncOperationType.DELETE_MEMORY:
                    self._memory_service.forget(op.entity_id)

            # Domain: Personal Context Focus
            elif op.entity_type == EntityType.CONTEXT_FOCUS:
                focus = CurrentFocus(
                    topic=str(op.payload.get("topic", "")),
                    activity=str(op.payload.get("activity", "")),
                    project_id=op.payload.get("project_id"),
                    goal_id=op.payload.get("goal_id"),
                )
                self._context_store.set_focus(user_id=user_id, focus=focus)

            # Domain: Personal Context Projects
            elif op.entity_type == EntityType.CONTEXT_PROJECT:
                if op.operation_type == SyncOperationType.UPSERT_PROJECT:
                    proj = Project(
                        project_id=op.entity_id,
                        name=str(op.payload.get("name", "")),
                        description=str(op.payload.get("description", "")),
                        status=str(op.payload.get("status", "active")),
                        priority=int(op.payload.get("priority", 0)),
                        current_focus=str(op.payload.get("current_focus", "")),
                    )
                    self._context_store.add_project(user_id=user_id, project=proj)
                elif op.operation_type == SyncOperationType.DELETE_PROJECT:
                    self._context_store.remove_project(user_id=user_id, project_id=op.entity_id)

            # Record in Core server deltas log for distribution to other nodes
            self._sync_repo.record_server_delta(
                entity_type=op.entity_type,
                entity_id=op.entity_id,
                operation_type=op.operation_type,
                payload=op.payload,
                origin_device_id=op.device_id,
                timestamp=op.created_at,
            )

            result = OperationResult(
                operation_id=op.operation_id,
                status=OperationStatus.APPLIED,
                message="Applied successfully.",
            )
            self._sync_repo.record_processed_operation(result, op)
            return result

        except Exception as exc:
            logger.error("Error applying operation %s: %s", op.operation_id, exc)
            return OperationResult(
                operation_id=op.operation_id,
                status=OperationStatus.REJECTED,
                message="Execution failure during sync application.",
                error=str(exc),
            )
