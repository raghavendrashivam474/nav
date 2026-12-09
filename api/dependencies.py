"""FastAPI dependency injection provider for ApplicationContainer."""

from __future__ import annotations

from typing import cast

from fastapi import Request

from runtime.application_container import ApplicationContainer


def get_container(request: Request) -> ApplicationContainer:
    """Retrieve ApplicationContainer from FastAPI app state."""
    return cast(ApplicationContainer, request.app.state.container)
