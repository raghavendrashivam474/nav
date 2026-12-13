# S-NIM-05 Phase 0 — Repository Reconnaissance Report

**Programme:** NAV — Initial Manifestation  
**Sprint:** S-NIM-05 (Personal Context, Memory & Intelligence Integration)  
**Baseline Release:** v-nim-04 (commit `6252f12`)  
**Feature Branch:** `sprint/s-nim-05-personal-context-memory`  
**Test Suite Baseline:** 1,178 passed, 1 skipped, 2 deselected (57.27s)  

---

## 1. Executive Summary

A thorough repository inspection of the `v-nim-04` baseline was conducted. NAV already possesses mature, working implementations of:
1. **Memory Service & Semantic Intelligence** (S6/S13: `MemoryRecord`, `MemoryQuery`, `MemoryService`, `SQLiteMemoryRepository`, `MemoryType`, `Importance`, `Confidence`, `LifecycleStatus`, `supersede`, `detect_contradictions`).
2. **Context Management & Store** (S12: `PersonalContext`, `Project`, `Goal`, `Commitment`, `CurrentFocus`, `DefaultContextManager`, `SQLiteContextStore`).
3. **Memory-Context Integrator** (S14: `MemoryContextIntegrator`, `ContextualSnapshot`, ranking by importance, confidence, and context tag overlap).
4. **Conversation Ledger** (S-NIM-02 / ADR-0027: `SQLiteLedgerRepository`, `TurnRecord`, device attribution).
5. **Research Subsystem** (S-NIM-04 / ADR-0031: `ResearchService`, `ResearchCapability`, `InvestigationRepository`, evidence synthesis, source provenance).
6. **Multi-device Sync & Security** (S-NIM-02/03: `SyncService`, `DeviceService`, `SecurityService`, trust boundaries).

### The Integration Gap
While these systems exist as clean independent modules, their **runtime integration** is incomplete:
- **Project Continuity:** When a user says *"Let's continue Aryntra OS"*, `PersonalContext.projects` contains static project records in `SQLiteContextStore`, but project-specific architectural decisions, recent discussion history, and outstanding questions in `MemoryService` and `LedgerRepository` are not resolved or synthesized for the reasoning engine.
- **Context Budget & Relevance Filtering:** `MemoryContextIntegrator` performs keyword matching on `PersonalContext` terms + prompt text, but lacks bounded token budgeting, project-scoped memory querying, and research evidence referencing.
- **Memory Lifecycle & Corrections:** `CognitionCapability` has regex handlers for basic `remember` and `forget`, but does not expose decision updating (`supersede`), conflict flagging (`detect_contradictions`), or project tagging via natural conversation.
- **Research Evidence Reuse:** Research findings from S-NIM-04 reside in research storage, but cannot be referenced in project context without manual duplication.

---

## 2. Component Inventory & Classification

| Component | File Path | Classification | Role in S-NIM-05 |
|:---|:---|:---|:---|
| `MemoryRecord` / `MemoryQuery` | `core/contracts/memory.py` | Implemented & Tested | Base memory contracts (S6/S13). Preserved. |
| `MemoryService` | `capabilities/memory/service.py` | Implemented & Tested | High-level memory operations, semantic defaults, `supersede`, contradiction detection. |
| `SQLiteMemoryRepository` | `capabilities/memory/sqlite_repo.py` | Implemented & Tested | SQLite table `memories` with semantic columns & JSON metadata. |
| `MemoryCapability` | `capabilities/memory/capability.py` | Implemented & Tested | Orchestrator capability wrapper for memory. |
| `PersonalContext` / `NavContext` | `core/contracts/context.py` | Implemented & Tested | Context dataclasses for projects, goals, focus, research session. |
| `SQLiteContextStore` | `core/context/sqlite_store.py` | Implemented & Tested | Persistent tables for `projects`, `goals`, `commitments`, `current_focus`. |
| `DefaultContextManager` | `core/context/default_manager.py` | Implemented & Tested | Concrete ContextManager for retrieving and updating NavContext. |
| `MemoryContextIntegrator` | `core/context/integration.py` | Implemented & Tested | Bridges Memory and Context into `ContextualSnapshot`. |
| `CognitionCapability` | `capabilities/cognition/cognition.py` | Implemented & Tested | Primary reasoning capability; calls `enrich_prompt_with_context`. |
| `ApplicationContainer` | `runtime/application_container.py` | Implemented & Tested | DI composition root. Connects memory, context, ledger, research. |
| `Conversation Route` | `api/routes/conversation.py` | Implemented & Tested | API endpoint for turns, SSE streaming, ledger logging, research dispatch. |
| `SQLiteLedgerRepository` | `core/ledger/sqlite_ledger_repo.py` | Implemented & Tested | Append-only conversation ledger with turn history. |
| `ResearchService` | `capabilities/research/service.py` | Implemented & Tested | External search, evidence extraction, synthesis. |
| `SecurityService` | `core/security/service.py` | Implemented & Tested | Actor identity, trust boundaries, device validation. |

---

## 3. Data Ownership & Storage Separation Verification

The repository demonstrates strict logical separation across storage boundaries:
- `data/nav_memory.db`: Stores explicit durable personal memories (`memories` table).
- `data/nav_context.db`: Stores active context (`users`, `sessions`, `conversations`, `projects`, `goals`, `commitments`, `current_focus`).
- `data/nav_ledger.db`: Stores append-only conversational turns with device attribution.
- `data/nav_devices.db`: Stores registered device identities and tokens.
- `data/nav_sync.db`: Stores delta sync log for cross-device consistency.

*S-NIM-05 will preserve this exact storage boundary architecture.*

---

## 4. Current Turn & Context Flow (As-Is)

```text
USER UTTERANCE -> api/routes/conversation.py
|
+--> 1. update_conversation_context()
+--> 2. Cognition._handle_memory() [Explicit regex for remember/forget]
+--> 3. append_turn(LedgerRepository)
+--> 4. ResearchIntentEvaluator.assess() -> ResearchService (if research intent)
+--> 5. Cognition.enrich_prompt_with_context():
|
+--> DefaultContextManager.get_context() -> NavContext
+--> MemoryContextIntegrator.build_snapshot() -> ContextualSnapshot
+--> Combines PersonalContext string + Relevant Memories string
+--> 6. AIGateway.generate() or generate_stream()
+--> 7. append_turn(LedgerRepository, assistant)
```

---

## 5. Recommended Minimal Integration Plan (S-NIM-05)

1. **Stage 2 (Contracts):**
   - Extend `MemoryContextIntegrator` / Context retrieval to support:
     - Project recognition & project-focused memory retrieval.
     - Bounded context budget limits (token/character limits).
     - Research evidence reference extraction (linking relevant investigation conclusions to projects).
   - Enhance `MemoryService` / `CognitionCapability` memory command parser to support:
     - Explicit decision updates / supersession ("We're no longer using X. Update that decision to Y").
     - Project association tags in memory records.
2. **Stage 3 (ADR & Architecture):**
   - Document ADR-0032: *Personal Context, Project Continuity and Memory Intelligence Integration*.
3. **Stage 4-7 (Implementation):**
   - Implement project continuity resolution in `core/context/integration.py` & `capabilities/cognition/cognition.py`.
   - Add integration tests for Scenarios A-F (Aryntra OS project continuity, preference retention, decision correction/supersession, research continuity, ambiguity handling, user forget control).
4. **Stage 8-9 (Validation & Release):**
   - Security verification (authentication, device attribution, cross-user isolation).
   - Full regression test run (1178+ tests passing).
   - Document completion report and tag `v-nim-05`.
