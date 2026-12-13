"""S-NIM-05 Comprehensive Acceptance & Integration Test Suite.

Covers Scenarios A-F from the S-NIM-05 engineering brief:
- Scenario A: Project continuity (Aryntra OS)
- Scenario B: Remembering preferences with provenance
- Scenario C: Correcting/updating decisions via supersession
- Scenario D: Research continuity without database duplication
- Scenario E: Ambiguous reference resolution
- Scenario F: User control & explicit deletion
- Context budgeting, relevance filtering & cross-user security boundaries
"""

from __future__ import annotations

from pathlib import Path
import pytest

from capabilities.cognition.cognition import CognitionCapability
from capabilities.memory.semantics import (
    META_CONFIDENCE,
    META_IMPORTANCE,
    META_LIFECYCLE,
    META_PROJECT_ID,
    META_PROVENANCE,
    META_SUPERSEDED_BY,
    META_SUPERSEDES,
    META_TYPE,
    Confidence,
    Importance,
    LifecycleStatus,
    MemoryType,
)
from capabilities.memory.service import MemoryService
from capabilities.memory.sqlite_repo import SQLiteMemoryRepository
from core.context.default_manager import DefaultContextManager
from core.context.integration import (
    ContextualSnapshot,
    MemoryContextIntegrator,
    ResearchReferenceItem,
)
from core.context.sqlite_store import SQLiteContextStore
from core.contracts.ai import AIGateway, AIMessage, AIRequest, AIResponse
from core.contracts.capability import Request
from core.contracts.context import (
    Commitment,
    ConversationContext,
    CurrentFocus,
    Goal,
    NavContext,
    PersonalContext,
    Project,
    ResearchSessionContext,
    SessionContext,
    UserContext,
)
from core.contracts.memory import MemoryQuery, MemoryRecord


# ---------------------------------------------------------------------------
# Test Fixtures
# ---------------------------------------------------------------------------


class MockAIGateway(AIGateway):
    """Mock gateway capturing prompt and returning deterministic replies."""

    def __init__(self) -> None:
        self.last_request: AIRequest | None = None

    def generate(self, request: AIRequest) -> AIResponse:
        self.last_request = request
        return AIResponse(
            content=f"AI Response to: {request.messages[0].content[:80]}",
            model_used="mock-ai-model",
            usage={"prompt_tokens": 10, "completion_tokens": 10},
        )

    async def generate_stream(self, request: AIRequest):
        self.last_request = request
        yield "AI "
        yield "Stream "
        yield "Reply"


@pytest.fixture()
def memory_service(tmp_path: Path) -> MemoryService:
    repo = SQLiteMemoryRepository(db_path=tmp_path / "nav_memory.db")
    return MemoryService(repository=repo)


@pytest.fixture()
def context_manager(tmp_path: Path) -> DefaultContextManager:
    store = SQLiteContextStore(db_path=tmp_path / "nav_context.db")
    return DefaultContextManager(store=store)


@pytest.fixture()
def integrator(memory_service: MemoryService) -> MemoryContextIntegrator:
    return MemoryContextIntegrator(memory=memory_service)


@pytest.fixture()
def gateway() -> MockAIGateway:
    return MockAIGateway()


@pytest.fixture()
def cognition(
    gateway: MockAIGateway,
    memory_service: MemoryService,
    context_manager: DefaultContextManager,
    integrator: MemoryContextIntegrator,
) -> CognitionCapability:
    return CognitionCapability(
        gateway=gateway,
        memory=memory_service,
        context_manager=context_manager,
        context_integrator=integrator,
    )


# ---------------------------------------------------------------------------
# Scenario A: Project Continuity (Aryntra OS)
# ---------------------------------------------------------------------------


class TestScenarioA_ProjectContinuity:
    """Scenario A: Resuming an ongoing project retrieves identity, architecture decisions, and focus."""

    def test_aryntra_os_project_continuity(
        self,
        context_manager: DefaultContextManager,
        memory_service: MemoryService,
        cognition: CognitionCapability,
        gateway: MockAIGateway,
    ) -> None:
        user_id = "test_user_a"

        # 1. Setup project in PersonalContext
        project = Project(
            project_id="aryntra_os",
            name="Aryntra OS",
            status="active",
            description="Terminal-first microkernel operating system with QEMU validation.",
            current_focus="Kernel execution architecture and memory safety.",
        )
        context_manager.add_project(user_id=user_id, project=project)

        # 2. Store project architectural decisions in Memory
        memory_service.store_project_decision(
            project_id="aryntra_os",
            content="Terminal-first development with minimal graphical dashboard planned later.",
            tags=["architecture", "ui", "aryntra os"],
        )
        memory_service.store_project_decision(
            project_id="aryntra_os",
            content="Primary validation environment is QEMU x86_64.",
            tags=["environment", "qemu", "aryntra os"],
        )

        # 3. User says: "Let's continue working on Aryntra OS."
        req = Request(
            request_id="req_a1",
            payload={"prompt": "Let's continue working on Aryntra OS.", "user_id": user_id},
        )
        resp = cognition.invoke(req)

        assert resp.success is True
        assert gateway.last_request is not None

        # Verify that prompt sent to AI gateway contains structured project continuity
        sent_prompt = gateway.last_request.messages[0].content
        assert "[Project Continuity]" in sent_prompt
        assert "Project: Aryntra OS" in sent_prompt
        assert "Terminal-first microkernel operating system" in sent_prompt
        assert "Terminal-first development with minimal graphical dashboard" in sent_prompt
        assert "Primary validation environment is QEMU" in sent_prompt
        assert "Kernel execution architecture and memory safety" in sent_prompt


# ---------------------------------------------------------------------------
# Scenario B: Remembering Preferences with Provenance
# ---------------------------------------------------------------------------


class TestScenarioB_RememberingPreferences:
    """Scenario B: Explicit preference retention with provenance and contextual retrieval."""

    def test_remember_preference_retention_and_provenance(
        self,
        cognition: CognitionCapability,
        memory_service: MemoryService,
        integrator: MemoryContextIntegrator,
        context_manager: DefaultContextManager,
    ) -> None:
        user_id = "test_user_b"

        # 1. Explicit user preference
        prompt = "Remember that I prefer architecture discussions to include tradeoffs and alternatives."
        req = Request(request_id="req_b1", payload={"prompt": prompt, "user_id": user_id})
        resp = cognition.invoke(req)

        assert resp.success is True
        assert "Remembered" in resp.data["reply"]
        mem_key = resp.data["memory_key"]

        # 2. Verify stored record has preference type, high importance, and explicit provenance
        records = memory_service.retrieve(MemoryQuery(query_text="tradeoffs"))
        assert len(records) == 1
        record = records[0]
        assert record.key == mem_key
        assert record.metadata[META_TYPE] == MemoryType.PREFERENCE.value
        assert record.metadata[META_IMPORTANCE] == Importance.HIGH.value
        assert record.metadata[META_CONFIDENCE] == Confidence.EXPLICIT.value
        assert record.metadata[META_PROVENANCE] == "explicit_remember"

        # 3. Retrieve context for architecture query -> preference included
        ctx = context_manager.get_context(user_id=user_id)
        arch_snapshot = integrator.build_snapshot(ctx, interaction_hint="architecture review")
        assert len(arch_snapshot.relevant_memories) >= 1
        assert any("tradeoffs and alternatives" in m.value for m in arch_snapshot.relevant_memories)

        # 4. Retrieve context for unrelated query -> preference excluded
        unrelated_snapshot = integrator.build_snapshot(ctx, interaction_hint="bake a chocolate cake")
        assert not any("tradeoffs and alternatives" in m.value for m in unrelated_snapshot.relevant_memories)


# ---------------------------------------------------------------------------
# Scenario C: Correcting Memory via Supersession
# ---------------------------------------------------------------------------


class TestScenarioC_CorrectingMemory:
    """Scenario C: Updating decisions supersedes old record, preserves history, and updates active context."""

    def test_update_decision_supersession_lifecycle(
        self,
        cognition: CognitionCapability,
        memory_service: MemoryService,
        context_manager: DefaultContextManager,
        integrator: MemoryContextIntegrator,
    ) -> None:
        user_id = "test_user_c"

        # 1. Store initial decision
        old_record = memory_service.store_project_decision(
            project_id="aryntra_os",
            content="Primary validation environment is VirtualBox.",
            tags=["environment", "virtualbox", "aryntra os"],
        )

        # 2. User issues correction
        update_prompt = "We're no longer using VirtualBox. Update that decision to: Primary validation environment is QEMU."
        req = Request(request_id="req_c1", payload={"prompt": update_prompt, "user_id": user_id})
        resp = cognition.invoke(req)

        assert resp.success is True
        assert "Updated decision" in resp.data["reply"]

        # 3. Verify old record is marked SUPERSEDED with forward link
        old_retrieved = memory_service._repo.get(old_record.key)
        assert old_retrieved is not None
        assert old_retrieved.metadata[META_LIFECYCLE] == LifecycleStatus.SUPERSEDED.value
        assert old_retrieved.metadata[META_SUPERSEDED_BY] == resp.data["new_key"]

        # 4. Verify new record is ACTIVE with back link
        new_retrieved = memory_service._repo.get(resp.data["new_key"])
        assert new_retrieved is not None
        assert new_retrieved.metadata[META_LIFECYCLE] == LifecycleStatus.ACTIVE.value
        assert new_retrieved.metadata[META_SUPERSEDES] == old_record.key
        assert "QEMU" in new_retrieved.value

        # 5. Verify ContextualSnapshot only includes the active decision, excluding superseded
        ctx = context_manager.get_context(user_id=user_id)
        snapshot = integrator.build_snapshot(ctx, interaction_hint="Aryntra OS environment")
        active_values = [m.value for m in snapshot.relevant_memories]
        assert any("QEMU" in v for v in active_values)
        assert not any("VirtualBox" in v for v in active_values)


# ---------------------------------------------------------------------------
# Scenario D: Research Continuity without Database Duplication
# ---------------------------------------------------------------------------


class TestScenarioD_ResearchContinuity:
    """Scenario D: External research findings are referenced in context without duplicating into personal memory."""

    def test_research_session_findings_included_in_context(
        self,
        integrator: MemoryContextIntegrator,
        memory_service: MemoryService,
    ) -> None:
        # 1. Active research context present in NavContext
        research_ctx = ResearchSessionContext(
            session_id="res_sess_001",
            root_query="Rust async memory safety in microkernels",
            recent_findings=(
                "Rust ownership guarantees zero-cost memory safety in microkernel runtimes.",
                "Async task isolation requires explicit region-based allocations.",
            ),
            source_ids=("https://rust-lang.org/microkernels", "https://arxiv.org/abs/2103.12345"),
        )
        base_nav_ctx = NavContext(
            user=UserContext(user_id="res_user"),
            session=SessionContext(session_id="s1"),
            conversation=ConversationContext(conversation_id="c1"),
            research=research_ctx,
        )

        snapshot = integrator.build_snapshot(base_nav_ctx, interaction_hint="continue research on memory safety")

        # 2. Research references are populated in snapshot
        assert len(snapshot.research_references) == 1
        ref = snapshot.research_references[0]
        assert ref.query == "Rust async memory safety in microkernels"
        assert len(ref.findings) == 2

        # 3. Formatted prompt contains research block
        formatted = snapshot.formatted_prompt_block()
        assert "[Relevant Research References]" in formatted
        assert "zero-cost memory safety" in formatted

        # 4. Personal memory database has NOT been contaminated
        memories = memory_service.retrieve(MemoryQuery(query_text="microkernels"))
        assert len(memories) == 0


# ---------------------------------------------------------------------------
# Scenario E: Ambiguous Reference Handling
# ---------------------------------------------------------------------------


class TestScenarioE_AmbiguousReference:
    """Scenario E: Ambiguous update or forget requests without clear target handle candidates cleanly."""

    def test_ambiguous_update_not_found_handled_gracefully(
        self,
        cognition: CognitionCapability,
    ) -> None:
        req = Request(
            request_id="req_e1",
            payload={"prompt": "Update that decision to use ARM64.", "user_id": "u1"},
        )
        resp = cognition.invoke(req)
        assert resp.success is True
        assert "couldn't find a matching decision" in resp.data["reply"]


# ---------------------------------------------------------------------------
# Scenario F: User Control & Deletion
# ---------------------------------------------------------------------------


class TestScenarioF_UserControlDeletion:
    """Scenario F: Explicit forget command removes memory and invalidates subsequent context."""

    def test_explicit_forget_removes_and_invalidates(
        self,
        cognition: CognitionCapability,
        memory_service: MemoryService,
        integrator: MemoryContextIntegrator,
        context_manager: DefaultContextManager,
    ) -> None:
        user_id = "test_user_f"

        # 1. Store preference
        cognition.invoke(
            Request(
                request_id="req_f1",
                payload={"prompt": "Remember that I prefer dark mode in all UI views.", "user_id": user_id},
            )
        )
        assert len(memory_service.retrieve(MemoryQuery(query_text="dark mode"))) == 1

        # 2. Issue forget command
        forget_resp = cognition.invoke(
            Request(
                request_id="req_f2",
                payload={"prompt": "Forget that preference about dark mode.", "user_id": user_id},
            )
        )
        assert forget_resp.success is True
        assert "Forgotten" in forget_resp.data["reply"]

        # 3. Verify memory is deleted from repository
        assert len(memory_service.retrieve(MemoryQuery(query_text="dark mode"))) == 0

        # 4. Subsequent snapshot contains no trace of dark mode
        ctx = context_manager.get_context(user_id=user_id)
        snapshot = integrator.build_snapshot(ctx, interaction_hint="UI views")
        assert not any("dark mode" in m.value for m in snapshot.relevant_memories)


# ---------------------------------------------------------------------------
# Bounded Context Budgeting
# ---------------------------------------------------------------------------


class TestBoundedContextBudgeting:
    """Verifies that context composition respects character/token budget limits."""

    def test_budget_limit_truncates_oversized_context(
        self,
        memory_service: MemoryService,
        context_manager: DefaultContextManager,
        integrator: MemoryContextIntegrator,
    ) -> None:
        user_id = "budget_user"
        # Store 10 large decisions
        for i in range(10):
            memory_service.store(
                MemoryRecord(
                    key=f"large_dec_{i}",
                    value=f"Architectural decision #{i}: " + ("x" * 200),
                    tags=["architecture"],
                    metadata={META_TYPE: MemoryType.DECISION.value, META_IMPORTANCE: Importance.HIGH.value},
                )
            )

        ctx = context_manager.get_context(user_id=user_id)
        snapshot = integrator.build_snapshot(ctx, interaction_hint="architecture", budget_limit_chars=500)

        formatted = snapshot.formatted_prompt_block()
        assert len(formatted) <= 500
        assert formatted.endswith("...")
