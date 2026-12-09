"""Runtime application container wiring NAV core services and capabilities."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ai.gateway.default_gateway import DefaultAIGateway
from capabilities.cognition.cognition import CognitionCapability
from capabilities.memory.service import MemoryService
from capabilities.memory.sqlite_repo import SQLiteMemoryRepository
from core.capabilities.registry import CapabilityRegistry
from core.context.default_manager import DefaultContextManager
from core.contracts.ai import AIGateway
from core.orchestration.orchestrator import Orchestrator
from core.security.service import SecurityService
from interfaces.interaction.interaction_layer import InteractionLayer
from runtime.session_manager import SessionManager


class ApplicationContainer:
    """Unified dependency injection container for headless NAV runtime."""

    def __init__(
        self,
        db_path: str | Path = "data/nav_memory.db",
        init_ai: bool = True,
    ) -> None:
        # 1. Security Plane
        self.security_service = SecurityService()

        # 2. Context & Memory Subsystem
        self.context_manager = DefaultContextManager()
        self.memory_repo = SQLiteMemoryRepository(db_path=db_path)
        self.memory_repo.initialize()
        self.memory_service = MemoryService(repository=self.memory_repo)

        # 3. AI Gateway
        self.ai_gateway: AIGateway | None = DefaultAIGateway() if init_ai else None

        # 4. Capability Registry
        self.registry = CapabilityRegistry()
        self.cognition_capability = CognitionCapability(
            gateway=self.ai_gateway,
            memory=self.memory_service,
        )
        self.registry.register(self.cognition_capability)

        # 5. Core Orchestrator
        self.orchestrator = Orchestrator(
            registry=self.registry,
            security_service=self.security_service,
        )

        # 6. Interaction Boundary Layer
        self.interaction_layer = InteractionLayer(orchestrator=self.orchestrator)

        # 7. Session Lifecycle Manager
        self.session_manager = SessionManager()

    def create_interaction_layer_for_session(self) -> InteractionLayer:
        """Create an isolated InteractionLayer instance for a new session."""
        return InteractionLayer(orchestrator=self.orchestrator)

    def health_status(self) -> dict[str, Any]:
        """Produce safe health and readiness metadata."""
        return {
            "status": "healthy",
            "version": "0.1.0",
            "capabilities": self.registry.list_capabilities(),
            "security_service": "active",
            "active_sessions": len(self.session_manager.list_sessions()),
        }
