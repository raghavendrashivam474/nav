"""FastAPI Application Factory for NAV Headless Runtime."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.middleware.security import SecurityBoundaryMiddleware
from api.routes.health import router as health_router
from runtime.application_container import ApplicationContainer


def create_app(container: ApplicationContainer | None = None) -> FastAPI:
    """Build and configure FastAPI instance with explicit container composition."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not hasattr(app.state, "container") or app.state.container is None:
            app.state.container = container or ApplicationContainer()
        yield
        # Explicit shutdown cleanup if needed
        app.state.container = None

    app = FastAPI(
        title="NAV Application Runtime",
        description="Navigate · Augment · Venture — Initial Manifestation API",
        version="0.1.0",
        lifespan=lifespan,
    )

    if container is not None:
        app.state.container = container

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "tauri://localhost"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # Security boundary middleware
    app.add_middleware(SecurityBoundaryMiddleware)

    # Include routes
    app.include_router(health_router)

    return app
