"""API routes for device pairing, lifecycle, and revocation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_container
from api.middleware.authentication import get_current_principal
from api.schemas.device import (
    ClaimPairingRequest,
    ClaimPairingResponse,
    CreatePairingChallengeRequest,
    DeviceListResponse,
    DeviceResponse,
    PairingChallengeResponse,
)
from core.contracts.device import AuthenticatedPrincipal
from runtime.application_container import ApplicationContainer

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post(
    "/pairing/challenge",
    response_model=PairingChallengeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_pairing_challenge(
    body: CreatePairingChallengeRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> PairingChallengeResponse:
    """Generate a single-use pairing challenge for enrolling a new node."""
    challenge = container.device_service.create_pairing_challenge(
        user_id=principal.user_id,
        expiry_seconds=body.expiry_seconds,
    )
    return PairingChallengeResponse(
        challenge_code=challenge.challenge_code,
        user_id=challenge.created_by_user_id,
        expires_at=challenge.expires_at,
        created_at=challenge.created_at,
    )


@router.post(
    "/pairing/claim",
    response_model=ClaimPairingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def claim_pairing(
    body: ClaimPairingRequest,
    container: ApplicationContainer = Depends(get_container),
) -> ClaimPairingResponse:
    """Claim a pairing challenge and obtain unique node credentials."""
    try:
        record, raw_token = container.device_service.claim_pairing_challenge(
            challenge_code=body.challenge_code,
            device_name=body.device_name,
            device_type=body.device_type,
            public_key=body.public_key,
            metadata=body.metadata,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    return ClaimPairingResponse(
        device_id=record.device_id,
        user_id=record.user_id,
        device_name=record.device_name,
        device_type=record.device_type,
        status=record.status,
        token=raw_token,
        created_at=record.created_at,
    )


@router.get("", response_model=DeviceListResponse)
async def list_devices(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> DeviceListResponse:
    """List all authorized and registered devices for the authenticated user."""
    records = container.device_service.list_devices(user_id=principal.user_id)
    devices = [
        DeviceResponse(
            device_id=d.device_id,
            user_id=d.user_id,
            device_name=d.device_name,
            device_type=d.device_type,
            status=d.status,
            created_at=d.created_at,
            last_seen_at=d.last_seen_at,
            metadata=d.metadata,
        )
        for d in records
    ]
    return DeviceListResponse(devices=devices, total=len(devices))


@router.post("/{device_id}/revoke", status_code=status.HTTP_200_OK)
async def revoke_device(
    device_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> dict[str, str]:
    """Revoke authorization for a registered device."""
    target_device = container.device_service.get_device(device_id)
    if target_device is None or target_device.user_id != principal.user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{device_id}' not found.",
        )

    ok = container.device_service.revoke_device(device_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not revoke device '{device_id}'.",
        )
    return {"device_id": device_id, "status": "revoked"}
