"""Application health and status endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from api.dependencies import get_container
from runtime.application_container import ApplicationContainer

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Application Health Check")
def health_check(
    container: ApplicationContainer = Depends(get_container),
) -> dict[str, Any]:
    """Exposes system health without leaking sensitive runtime state or secrets."""
    return container.health_status()
