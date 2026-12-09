"""Application composition container for NAV headless runtime.
Initializes capabilities, security, orchestration, and interaction layer
in explicit dependency order.
"""

from __future__ import annotations

import os
from typing import Any

from ai.gateway.default_gateway import DefaultAIGateway
from capabilities.cognition.cognition import CognitionCapability
from capabilities.memory.service import MemoryService
from capabilities.memory.sqlite_repo import SQLiteMemoryRepository
from core.capabilities.registry import CapabilityRegistry
from core.context.default_manager import DefaultContextManager
from core.log import get_logger
from core.orchestration.orchestrator import Orchestrator
from core.security.service import SecurityService
from interfaces.interaction.interaction_layer import InteractionLayer

logger = get_logger("NAV.ApplicationContainer")


class ApplicationContainer:
    """Manages the lifecycle and dependency graph of the NAV application runtime."""

    def __init__(
        self,
        db_path: str = "data/nav_memory.db",
        default_capability: str = "cognition",
        init_ai: bool = True,
    ) -> None:
        self.db_path = db_path
        self.default_capability = default_capability
        self.init_ai = init_ai

        self.registry = CapabilityRegistry()
        self.security_service = SecurityService()
        self.context_manager = DefaultContextManager()

        # Persistence & Capabilities
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self.memory_repo = SQLiteMemoryRepository(db_path=self.db_path)
        self.memory_service = MemoryService(repository=self.memory_repo)

        self.ai_gateway: DefaultAIGateway | None = None
        if self.init_ai:
            try:
                self.ai_gateway = DefaultAIGateway()
            except Exception as e:
                logger.warning("DefaultAIGateway initialization deferred/failed: %s", e)

        self.cognition_capability = CognitionCapability(
            gateway=self.ai_gateway,
            memory=self.memory_service,
        )
        self.registry.register(self.cognition_capability)

        # Core Spine
        self.orchestrator = Orchestrator(
            registry=self.registry,
            security_service=self.security_service,
        )
        self.interaction_layer = InteractionLayer(
            orchestrator=self.orchestrator,
            default_capability=self.default_capability,
        )
        logger.info("ApplicationContainer successfully composed.")

    def health_status(self) -> dict[str, Any]:
        """Return non-sensitive runtime health overview."""
        return {
            "status": "healthy",
            "version": "0.1.0",
            "capabilities": self.registry.list_capabilities(),
            "ai_gateway": self.ai_gateway is not None,
            "security_service": True,
        }
