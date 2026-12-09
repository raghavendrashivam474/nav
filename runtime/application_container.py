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
from core.context.integration import MemoryContextIntegrator
from core.context.sqlite_store import SQLiteContextStore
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
        context_db_path: str | Path = "data/nav_context.db",
        init_ai: bool = True,
    ) -> None:
        # 1. Security Plane
        self.security_service = SecurityService()

        # 2. Context Subsystem with persistent SQLite backing
        self.context_store = SQLiteContextStore(db_path=context_db_path)
        self.context_manager = DefaultContextManager(store=self.context_store)

        # 3. Memory Subsystem with persistent SQLite backing
        self.memory_repo = SQLiteMemoryRepository(db_path=db_path)
        self.memory_repo.initialize()
        self.memory_service = MemoryService(repository=self.memory_repo)

        # 4. Context-Memory Integrator
        self.context_integrator = MemoryContextIntegrator(memory=self.memory_service)

        # 5. AI Gateway
        self.ai_gateway: AIGateway | None = DefaultAIGateway() if init_ai else None

        # 6. Capability Registry & Cognition with wired context and memory
        self.registry = CapabilityRegistry()
        self.cognition_capability = CognitionCapability(
            gateway=self.ai_gateway,
            memory=self.memory_service,
            context_manager=self.context_manager,
            context_integrator=self.context_integrator,
        )
        self.registry.register(self.cognition_capability)

        # 7. Core Orchestrator
        self.orchestrator = Orchestrator(
            registry=self.registry,
            security_service=self.security_service,
        )

        # 8. Interaction Boundary Layer
        self.interaction_layer = InteractionLayer(orchestrator=self.orchestrator)

        # 9. Session Lifecycle Manager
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
