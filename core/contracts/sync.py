"""Contracts for outbox delta synchronization and conflict resolution (ADR-0029)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class SyncOperationType(str, Enum):
    APPEND_TURN = "append_turn"
    UPSERT_SESSION = "upsert_session"
    DELETE_SESSION = "delete_session"
    UPSERT_MEMORY = "upsert_memory"
    DELETE_MEMORY = "delete_memory"
    SET_FOCUS = "set_focus"
    UPSERT_PROJECT = "upsert_project"
    DELETE_PROJECT = "delete_project"


class EntityType(str, Enum):
    TURN = "turn"
    SESSION = "session"
    MEMORY = "memory"
    CONTEXT_FOCUS = "context_focus"
    CONTEXT_PROJECT = "context_project"


class OperationStatus(str, Enum):
    APPLIED = "applied"
    DUPLICATE = "duplicate"
    CONFLICT_RESOLVED = "conflict_resolved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class OutboxOperation:
    """A single queued mutation generated on an edge node."""

    operation_id: str
    device_id: str
    entity_type: EntityType
    entity_id: str
    operation_type: SyncOperationType
    payload: dict[str, Any]
    created_at: datetime
    base_revision: int = 1


@dataclass(frozen=True)
class OperationResult:
    """Outcome of processing a single outbox operation on Private Core."""

    operation_id: str
    status: OperationStatus
    message: str = ""
    error: str | None = None


@dataclass(frozen=True)
class SyncDeltaItem:
    """A server-originated delta transmitted to edge nodes during pull."""

    entity_type: EntityType
    entity_id: str
    operation_type: SyncOperationType
    payload: dict[str, Any]
    server_timestamp: datetime
    origin_device_id: str


@dataclass(frozen=True)
class SyncBatchRequest:
    """Batch payload transmitted from edge node to Private Core."""

    device_id: str
    operations: list[OutboxOperation]
    last_sync_timestamp: datetime | None = None


@dataclass(frozen=True)
class SyncDeltaPackage:
    """Sync response from Private Core acknowledging operations and providing server deltas."""

    server_timestamp: datetime
    acknowledged_ids: list[str] = field(default_factory=list)
    results: list[OperationResult] = field(default_factory=list)
    inbound_deltas: list[SyncDeltaItem] = field(default_factory=list)
