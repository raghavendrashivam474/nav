"""FastAPI application factory and middleware configuration."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.middleware.security import SecurityBoundaryMiddleware
from api.routes.conversation import router as conversation_router
from api.routes.devices import router as devices_router
from api.routes.health import router as health_router
from api.routes.sessions import router as sessions_router
from api.routes.sync import router as sync_router
from api.routes.voice import router as voice_router
from runtime.application_container import ApplicationContainer


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if not hasattr(app.state, "container") or app.state.container is None:
        app.state.container = ApplicationContainer()
    yield


def create_app(container: ApplicationContainer | None = None) -> FastAPI:
    """Build and configure the headless NAV FastAPI application."""
    app = FastAPI(
        title="NAV Headless Manifestation API",
        version="0.1.0",
        description="Unified headless cognitive runtime and client communication boundary for NAV.",
        lifespan=lifespan,
    )
    app.state.container = container or ApplicationContainer()

    # 1. Deterministic Security Boundary Middleware
    app.add_middleware(SecurityBoundaryMiddleware)

    # 2. CORS Middleware with restricted origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. Router composition
    app.include_router(health_router)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(devices_router, prefix="/api/v1")
    app.include_router(sessions_router, prefix="/api/v1")
    app.include_router(conversation_router, prefix="/api/v1")
    app.include_router(sync_router, prefix="/api/v1")
    app.include_router(voice_router, prefix="/api/v1")

    return app
