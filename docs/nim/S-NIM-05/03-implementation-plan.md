# S-NIM-05 — Implementation Plan

**Programme:** NAV — Initial Manifestation  
**Sprint:** S-NIM-05  
**Document:** 03-implementation-plan.md  

---

## Stage-by-Stage Execution Plan

### Stage 1: Reconnaissance (Completed)
- Baseline verified at `v-nim-04` (`6252f12`), branch `sprint/s-nim-05-personal-context-memory`.
- 1,178 baseline tests verified passing.
- `01-reconnaissance.md` produced.

### Stage 2 & 3: Contracts, Architecture & ADR (In Progress)
- Produce `02-memory-context-contracts.md`, `03-implementation-plan.md`, `04-architecture.md`.
- Record ADR-0032 (`docs/architecture/decisions/0032-personal-context-memory-intelligence-integration.md`).

### Stage 4: Memory Lifecycle & Update Enhancements
- Enhance `capabilities/memory/service.py`:
  - Add update/correction detection (`is_update_request`, `extract_update_details`).
  - Add helper for project-tagged memory creation.
  - Enhance `detect_contradictions` and `supersede` to handle project decisions.
- Enhance `capabilities/cognition/cognition.py`:
  - Support natural update/correction commands ("We're no longer using X. Update decision to Y").
  - Support project-aware memory storage.

### Stage 5: Contextual Retrieval, Project Continuity & Bounded Composition
- Enhance `core/context/integration.py` (`MemoryContextIntegrator`):
  - Add project recognition: identify project from `interaction_hint` matching `PersonalContext.projects`.
  - Add project-scoped retrieval: retrieve decisions and facts matching project name / ID.
  - Add research evidence referencing: integrate active/retained investigation findings for the project.
  - Implement bounded context budget (`max_budget_chars`, truncation, deduplication).
  - Add `formatted_prompt_block()` on `ContextualSnapshot` for clean prompt composition.

### Stage 6: Cognition & Conversation API Integration
- Update `capabilities/cognition/cognition.py` to use structured snapshot blocks.
- Ensure streaming (`generate_stream`) and non-streaming (`generate`) in `api/routes/conversation.py` seamlessly receive structured context.
- Verify lightweight execution for ordinary conversational turns.

### Stage 7: Comprehensive Integration & Acceptance Testing
- Implement dedicated S-NIM-05 test suite in `tests/test_s_nim_05_personal_context.py` covering:
  - Scenario A: Project continuity (Aryntra OS project resume with architecture decisions).
  - Scenario B: Preference retention and retrieval with provenance.
  - Scenario C: Memory correction and supersession.
  - Scenario D: Research continuity (evidence reuse without database duplication).
  - Scenario E: Ambiguous reference resolution / clarification.
  - Scenario F: Deletion and user forget control.
  - Context budget limits and exclusion of irrelevant memories.
  - Security / authentication isolation.

### Stage 8: Privacy, Security & Regression Validation
- Run full test suite across all 1,178+ existing tests + new S-NIM-05 tests.
- Verify device attribution and security trust boundaries.

### Stage 9: Release Handover
- Complete documentation (`05-memory-lifecycle.md` through `10-completion-report.md`).
- Merge branch and tag `v-nim-05`.
