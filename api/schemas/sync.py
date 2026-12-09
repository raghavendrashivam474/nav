"""Schemas for outbox delta synchronization (ADR-0029)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from core.contracts.sync import EntityType, OperationStatus, SyncOperationType


class OutboxOperationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: str = Field(..., description="Unique operation identifier (UUIDv4)")
    device_id: str = Field(..., description="Originating edge device identifier")
    entity_type: EntityType = Field(..., description="Target entity domain")
    entity_id: str = Field(..., description="Target entity identifier")
    operation_type: SyncOperationType = Field(..., description="Type of mutation")
    payload: dict[str, Any] = Field(default_factory=dict, description="Operation parameters")
    created_at: datetime = Field(..., description="Device local generation timestamp")
    base_revision: int = Field(default=1, description="Entity base revision at mutation")


class SyncBatchRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(..., description="Sender device identifier")
    operations: list[OutboxOperationSchema] = Field(
        default_factory=list, description="Ordered batch of pending outbox mutations"
    )
    last_sync_timestamp: datetime | None = Field(
        default=None, description="Last recorded sync timestamp on device"
    )


class OperationResultSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: str
    status: OperationStatus
    message: str = ""
    error: str | None = None


class SyncDeltaItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: EntityType
    entity_id: str
    operation_type: SyncOperationType
    payload: dict[str, Any]
    server_timestamp: datetime
    origin_device_id: str


class SyncDeltaPackageSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    server_timestamp: datetime
    acknowledged_ids: list[str]
    results: list[OperationResultSchema]
    inbound_deltas: list[SyncDeltaItemSchema]
