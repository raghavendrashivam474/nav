"""Runtime application container wiring NAV core services and capabilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ai.gateway.default_gateway import DefaultAIGateway
from capabilities.cognition.cognition import CognitionCapability
from capabilities.memory.service import MemoryService
from capabilities.memory.sqlite_repo import SQLiteMemoryRepository
from capabilities.research.capability import ResearchCapability
from capabilities.research.progress import ProgressReporter
from capabilities.research.retrieval import HttpxRetriever
from capabilities.research.service import ResearchService
from core.capabilities.registry import CapabilityRegistry
from core.context.default_manager import DefaultContextManager
from core.context.integration import MemoryContextIntegrator
from core.context.sqlite_store import SQLiteContextStore
from core.contracts.ai import AIGateway
from core.contracts.research import SearchProvider, SourceRetriever
from core.device.service import DeviceService
from core.device.sqlite_device_repo import SQLiteDeviceRepository
from core.ledger.sqlite_ledger_repo import SQLiteLedgerRepository
from core.orchestration.adaptive_router import AdaptiveExecutionRouter
from core.orchestration.orchestrator import Orchestrator
from core.security.service import SecurityService
from core.sync.service import SyncService
from core.sync.sqlite_sync_repo import SQLiteSyncRepository
from interfaces.interaction.interaction_layer import InteractionLayer
from interfaces.voice.contracts import SpeechToText, TextToSpeech
from interfaces.voice.stt.mock_stt import MockSTT
from interfaces.voice.tts.mock_tts import MockTTS
from runtime.session_manager import SessionManager


class ApplicationContainer:
    """Unified dependency injection container for headless NAV runtime."""

    def __init__(
        self,
        db_path: str | Path = "data/nav_memory.db",
        context_db_path: str | Path = "data/nav_context.db",
        device_db_path: str | Path = "data/nav_devices.db",
        ledger_db_path: str | Path = "data/nav_ledger.db",
        sync_db_path: str | Path = "data/nav_sync.db",
        init_ai: bool = True,
        stt_provider: SpeechToText | None = None,
        tts_provider: TextToSpeech | None = None,
        search_provider: SearchProvider | None = None,
        source_retriever: SourceRetriever | None = None,
        progress_reporter: ProgressReporter | None = None,
    ) -> None:
        # 1. Security Plane
        self.security_service = SecurityService()

        # 2. Device Identity & Management Subsystem (ADR-0026)
        self.device_repo = SQLiteDeviceRepository(db_path=device_db_path)
        self.device_service = DeviceService(repository=self.device_repo)

        # 3. Context Subsystem with persistent SQLite backing
        self.context_store = SQLiteContextStore(db_path=context_db_path)
        self.context_manager = DefaultContextManager(store=self.context_store)

        # 4. Memory Subsystem with persistent SQLite backing
        self.memory_repo = SQLiteMemoryRepository(db_path=db_path)
        self.memory_repo.initialize()
        self.memory_service = MemoryService(repository=self.memory_repo)

        # 5. Context-Memory Integrator
        self.context_integrator = MemoryContextIntegrator(memory=self.memory_service)

        # 6. AI Gateway
        self.ai_gateway: AIGateway | None = DefaultAIGateway() if init_ai else None

        # 7. Capability Registry & Cognition with wired context and memory
        self.registry = CapabilityRegistry()
        self.cognition_capability = CognitionCapability(
            gateway=self.ai_gateway,
            memory=self.memory_service,
            context_manager=self.context_manager,
            context_integrator=self.context_integrator,
        )
        self.registry.register(self.cognition_capability)

        # 7b. Research Capability & Service (S-NIM-04, ADR-0031)
        self.retriever = source_retriever or HttpxRetriever()
        self.research_service = ResearchService(
            gateway=self.ai_gateway,
            search_provider=search_provider,
            retriever=self.retriever,
            progress_reporter=progress_reporter,
        )
        self.research_capability = ResearchCapability(
            service=self.research_service,
            gateway=self.ai_gateway,
            memory=self.memory_service,
        )
        self.registry.register(self.research_capability)

        # 8. Adaptive Execution Router (ADR-0028)
        self.execution_router = AdaptiveExecutionRouter(
            security_service=self.security_service,
            core_node_id="nav_core",
        )

        # 9. Core Orchestrator with registered capabilities
        self.orchestrator = Orchestrator(
            registry=self.registry,
            security_service=self.security_service,
        )

        # 10. Interaction Boundary Layer
        self.interaction_layer = InteractionLayer(orchestrator=self.orchestrator)

        # 11. Durable Conversation Ledger (ADR-0027)
        self.ledger_repo = SQLiteLedgerRepository(db_path=ledger_db_path)

        # 12. Session Lifecycle Manager with ledger hydration
        self.session_manager = SessionManager(
            ledger_repo=self.ledger_repo,
            interaction_layer_factory=self.create_interaction_layer_for_session,
        )

        # 13. Synchronization Subsystem (ADR-0029)
        self.sync_repo = SQLiteSyncRepository(db_path=sync_db_path)
        self.sync_service = SyncService(
            sync_repo=self.sync_repo,
            ledger_repo=self.ledger_repo,
            context_store=self.context_store,
            memory_service=self.memory_service,
            device_service=self.device_service,
        )

        # 14. Voice Plane (SpeechToText and TextToSpeech providers)
        if stt_provider is not None:
            self.stt_provider = stt_provider
        else:
            try:
                from interfaces.voice.stt.factory import create_stt

                self.stt_provider = create_stt()
            except Exception:
                self.stt_provider = MockSTT()

        if tts_provider is not None:
            self.tts_provider = tts_provider
        else:
            try:
                from interfaces.voice.tts.factory import create_tts

                self.tts_provider = create_tts()
            except Exception:
                self.tts_provider = MockTTS()

    def create_interaction_layer_for_session(self) -> InteractionLayer:
        """Create an isolated InteractionLayer instance for a session."""
        return InteractionLayer(orchestrator=self.orchestrator)

    def health_status(self) -> dict[str, Any]:
        """Produce safe health and readiness metadata."""
        return {
            "status": "healthy",
            "version": "0.1.0",
            "capabilities": self.registry.list_capabilities(),
            "security_service": "active",
            "active_sessions": len(self.session_manager.list_sessions()),
            "registered_devices": len(self.device_service.list_devices()),
        }
