"""Server-controlled session authentication and token validation.
Implements ADR-0021 and ADR-0026 trust boundaries.
Supports cryptographic device token verification and fallback dev-token compatibility.
"""
from __future__ import annotations

import os
import secrets

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api.dependencies import get_container
from core.contracts.device import AuthenticatedPrincipal, DeviceType
from runtime.application_container import ApplicationContainer

_bearer_scheme = HTTPBearer(auto_error=False)

DEFAULT_DEV_TOKEN = os.environ.get("NAV_API_TOKEN", "nav-dev-secret-token")


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
    container: ApplicationContainer = Depends(get_container),
) -> AuthenticatedPrincipal:
    """Validate Bearer authentication token against registered devices or dev token."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    # 1. First check registered cryptographic devices
    principal = container.device_service.authenticate_token(token)
    if principal is not None:
        return principal

    # 2. Fallback to developer environment static token for backward compatibility
    expected_dev_token = os.environ.get("NAV_API_TOKEN", DEFAULT_DEV_TOKEN)
    if secrets.compare_digest(token, expected_dev_token):
        return AuthenticatedPrincipal(
            user_id="user_default",
            device_id="dev_web_dev_root",
            device_type=DeviceType.WEB_DEV,
            is_authenticated=True,
        )

    # 3. Reject invalid or revoked token
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Invalid or revoked authentication token.",
    )


def get_current_user_token(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> str:
    """Legacy helper returning user token for existing endpoint signatures."""
    return principal.user_id
