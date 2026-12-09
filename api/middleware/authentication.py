"""Server-controlled session authentication and token validation.
Implements ADR-0021 trust boundary.
"""

from __future__ import annotations

import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer_scheme = HTTPBearer(auto_error=False)

# Configurable dev/prod token
DEFAULT_DEV_TOKEN = os.environ.get("NAV_API_TOKEN", "nav-dev-secret-token")


def get_current_user_token(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
) -> str:
    """Validate Bearer authentication token."""
    expected_token = os.environ.get("NAV_API_TOKEN", DEFAULT_DEV_TOKEN)
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Timing-safe comparison
    if not secrets.compare_digest(credentials.credentials, expected_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid authentication token.",
        )
    return credentials.credentials
