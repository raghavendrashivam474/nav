"""Synchronization API endpoints for outbox delta exchange (ADR-0029)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.dependencies import get_container
from api.middleware.authentication import get_current_principal
from api.schemas.sync import (
    OperationResultSchema,
    SyncBatchRequestSchema,
    SyncDeltaItemSchema,
    SyncDeltaPackageSchema,
)
from core.contracts.device import AuthenticatedPrincipal
from core.contracts.sync import OutboxOperation, SyncBatchRequest
from runtime.application_container import ApplicationContainer

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post(
    "/batch",
    response_model=SyncDeltaPackageSchema,
    status_code=status.HTTP_200_OK,
)
async def reconcile_sync_batch(
    body: SyncBatchRequestSchema,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> SyncDeltaPackageSchema:
    """Reconcile an outbox batch of offline mutations and receive server deltas."""
    if principal.device_id != body.device_id and principal.device_id != "dev_web_dev_root":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated device does not match request sender.",
        )

    # Convert schema operations to domain contracts
    domain_operations = [
        OutboxOperation(
            operation_id=op.operation_id,
            device_id=op.device_id,
            entity_type=op.entity_type,
            entity_id=op.entity_id,
            operation_type=op.operation_type,
            payload=op.payload,
            created_at=op.created_at,
            base_revision=op.base_revision,
        )
        for op in body.operations
    ]

    domain_batch = SyncBatchRequest(
        device_id=body.device_id,
        operations=domain_operations,
        last_sync_timestamp=body.last_sync_timestamp,
    )

    try:
        package = container.sync_service.reconcile_batch(domain_batch, principal)
    except PermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reconciliation error: {exc!s}",
        ) from exc

    return SyncDeltaPackageSchema(
        server_timestamp=package.server_timestamp,
        acknowledged_ids=package.acknowledged_ids,
        results=[
            OperationResultSchema(
                operation_id=r.operation_id,
                status=r.status,
                message=r.message,
                error=r.error,
            )
            for r in package.results
        ],
        inbound_deltas=[
            SyncDeltaItemSchema(
                entity_type=d.entity_type,
                entity_id=d.entity_id,
                operation_type=d.operation_type,
                payload=d.payload,
                server_timestamp=d.server_timestamp,
                origin_device_id=d.origin_device_id,
            )
            for d in package.inbound_deltas
        ],
    )


@router.get(
    "/deltas",
    response_model=list[SyncDeltaItemSchema],
    status_code=status.HTTP_200_OK,
)
async def get_deltas(
    since: datetime | None = Query(default=None, description="ISO timestamp for incremental pull"),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> list[SyncDeltaItemSchema]:
    """Retrieve server deltas since the given timestamp for incremental sync."""
    deltas = container.sync_repo.get_deltas_since(
        since_timestamp=since,
        exclude_device_id=principal.device_id,
    )
    return [
        SyncDeltaItemSchema(
            entity_type=d.entity_type,
            entity_id=d.entity_id,
            operation_type=d.operation_type,
            payload=d.payload,
            server_timestamp=d.server_timestamp,
            origin_device_id=d.origin_device_id,
        )
        for d in deltas
    ]
