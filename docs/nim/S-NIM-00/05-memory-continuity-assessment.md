# S-NIM-00 Deliverable 05: Memory, Continuity & Context Architecture Assessment

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Cognitive Architecture & Core Systems  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary

NAV possesses an advanced, mature memory and context intelligence foundation built across S6, S11, S12, S13, and S14. It features a standalone SQLite persistence repository with schema migrations, typed memory classifications (`MemoryType`), tiered importance ranks (`Importance`), provenance and confidence tracking (`Confidence`), lifecycle evolution tracking (`supersede`), contradiction detection, and a memory-to-context integrator (`MemoryContextIntegrator`).

However, the assessment identifies a **critical runtime disconnect**:

1. **Unwired Context Bridge**: `MemoryContextIntegrator` (S14) and `DefaultContextManager` (S12) exist and pass comprehensive unit tests, but are **not connected to `CognitionCapability` or `InteractionLayer`**.
2. **Naive Cognition Memory Injection**: `CognitionCapability` performs a primitive substring query (`MemoryQuery(query_text=prompt[:50], limit=5)`) and dumps raw key-value pairs into the prompt, bypassing all personal context, projects, goals, and semantic ranking.
3. **Context Volatility**: `ContextStore` is strictly in-memory (dict-based). While memories persist in SQLite (`data/nav_memory.db`), personal context (projects, goals, commitments, current focus) and session context vanish upon process termination.
4. **Keyword vs Semantic Search**: Memory retrieval relies on SQL `LIKE %query%` matching without dense vector indexing.

This document evaluates the existing implementations, identifies architectural gaps, and specifies the migration strategy for S-NIM-01.

---

## 2. Inventory of Existing Memory & Context Artifacts

| Component | Path | Responsibilities | Dependencies |
| :--- | :--- | :--- | :--- |
| **Memory Contracts** | `core/contracts/memory.py` | `MemoryRecord`, `MemoryQuery`, `MemoryCapabilityInterface` | Standard library dataclasses |
| **Context Contracts** | `core/contracts/context.py` | `NavContext`, `UserContext`, `SessionContext`, `ConversationContext`, `PersonalContext` (`Project`, `Goal`, `Commitment`, `CurrentFocus`), `ResearchSessionContext` | Standard library dataclasses |
| **Memory Semantics** | `capabilities/memory/semantics.py` | Typed enums: `MemoryType`, `Importance`, `Confidence`, `LifecycleStatus`, default enrichers | Standard library `enum` |
| **Memory Service** | `capabilities/memory/service.py` | High-level operations, intent detection (`remember`, `forget`), lifecycle `supersede()`, `detect_contradictions()` | `MemoryRepository`, `core.contracts.memory` |
| **Memory Capability** | `capabilities/memory/capability.py` | Dual interface: `Capability` (for Orchestrator) and `MemoryCapabilityInterface` | `Capability`, `Request`, `Response`, `MemoryService` |
| **SQLite Repository** | `capabilities/memory/sqlite_repo.py` | Persistent SQLite engine, table `memories`, idempotent S13 schema column migrations, JSON serialization | Standard library `sqlite3` |
| **Context Manager ABC** | `core/context/context_manager.py` | Abstract contract for getting/updating `NavContext` snapshots | `core.contracts.context` |
| **Context Store** | `core/context/store.py` | In-memory storage for users, sessions, conversations, and personal contexts | Standard library |
| **Default Context Mgr** | `core/context/default_manager.py` | Concrete implementation of `ContextManager` wrapping `ContextStore` | `ContextStore`, `core.contracts.context` |
| **Memory-Context Integrator** | `core/context/integration.py` | S14 bridge: extracts context relevance terms, queries memory, filters active records, ranks by semantics, builds `ContextualSnapshot` | `core.contracts.memory`, `core.contracts.context` |

---

## 3. Deep-Dive: Memory Intelligence & Lifecycle (S13)

### 3.1 Semantic Model

Memories in NAV are enriched via well-known metadata keys defined in `capabilities/memory/semantics.py`:

- **Classification (`MemoryType`)**: `fact`, `preference`, `decision`, `goal`, `commitment`, `observation`, `instruction`, `temporary`.
- **Importance (`Importance`)**: `low` (1), `normal` (2), `high` (3), `critical` (4).
- **Confidence (`Confidence`)**: `explicit` (direct user statement), `observed` (system action/result), `inferred` (synthesized/derived), `imported`, `system`.  
  *Core Architectural Rule*: NAV must never silently turn an inference into a fact (`Confidence.INFERRED != Confidence.EXPLICIT`).
- **Lifecycle (`LifecycleStatus`)**: `active`, `superseded`, `archived`.

### 3.2 Decision Evolution via `supersede()`

When updating knowledge, NAV avoids destructive in-place overwrites:

```python
def supersede(self, old_key: str, new_record: MemoryRecord) -> bool:
    # 1. Fetch old record
    # 2. Mark old as LifecycleStatus.SUPERSEDED with superseded_by = new_record.key
    # 3. Store new record with metadata["supersedes"] = old_key
    # 4. Atomically commit both
```

This preserves an immutable, auditable graph of decision evolution.

### 3.3 Contradiction Detection

`MemoryService.detect_contradictions(record)` queries active records with identical `memory_type` and intersecting tags. If their stored values differ, it flags them as potential contradictions without auto-deleting, deferring resolution to higher layers or explicit user confirmation.

---

## 4. Deep-Dive: Context Integration (S14)

### 4.1 Architecture and Boundary Integrity

`core/context/integration.py` was designed under strict clean-architecture constraints:

- **No Reverse Dependencies**: It depends only on `core/contracts/` (`MemoryCapabilityInterface`, `NavContext`), never importing from `capabilities/`. Semantic values are referenced as constants.
- **Strictly Read-Only**: `MemoryContextIntegrator` never writes to Memory or mutates Context.
- **Fail-Safe**: If memory retrieval throws an exception, it catches it and returns an un-enriched `ContextualSnapshot` containing the original base context.

### 4.2 Relevance & Ranking Pipeline

```text
PersonalContext (projects, goals, commitments, focus) + Interaction Hint
    │
    ▼
1. Relevance Extraction (extract search keywords across dimensions)
    │
    ▼
2. Memory Query (retrieve active candidate records via MemoryCapabilityInterface)
    │
    ▼
3. Active Lifecycle Filter (reject superseded and archived items)
    │
    ▼
4. Multi-Factor Semantic Ranking
    Score = Importance (CRITICAL..LOW * 2.0)
          + Confidence (EXPLICIT=3.0, OBSERVED=2.0, INFERRED=1.0)
          + Type Relevance (PREFERENCE, DECISION, GOAL, etc. = 2.0)
          + Tag Overlap with PersonalContext (overlap * 1.5)
    │
    ▼
5. ContextualSnapshot Generation (top N MemoryContextItems with full provenance)
```

---

## 5. Architectural Gap Analysis: Existing System vs Target Manifestation

| Dimension | Baseline State (v2.9) | Target Manifestation Need | Architectural Gap |
| :--- | :--- | :--- | :--- |
| **Cognition Prompt Context** | Primitive substring lookup `prompt[:50]`, outputs raw JSON strings. | Rich prompt injection combining persona, personal context, ranked active memories, and multi-turn history. | **High.** Cognition completely ignores `ContextManager` and `MemoryContextIntegrator`. |
| **Context Persistence** | `ContextStore` holds user, project, goal, and focus data in volatile Python dictionaries. | User goals, active projects, and preferences must persist across restarts. | **High.** Context state resets when NAV is restarted. |
| **Conversation Continuity** | Volatile `ConversationContext` (only tracks turn count and summary string; not passed to LLM). | Multi-turn message history stored and assembled dynamically within token budget. | **Critical.** Discussed in Deliverable 03; conversational thread lost turn-to-turn. |
| **Search / Retrieval** | Exact substring matching via SQL `LIKE %query%`. | Semantic search capable of matching synonymous concepts (e.g., "shopping list" with "groceries"). | **Medium.** SQL `LIKE` is performant and deterministic, but rigid. Pluggable embeddings recommended. |
| **Interaction Layer Context** | `InteractionLayer` maintains `NAVInteractionState` and handles `GOAL_CONTROL` actions, but lacks direct context injection into `_handle_conversation()`. | Unified interaction context orchestrating research context, personal context, and memory context. | **Medium.** `InteractionLayer` is structured as a facade but not connected to context managers. |

---

## 6. S-NIM-01 Implementation Blueprint

### 6.1 Unified SQLite Context Store

To eliminate context volatility without introducing heavy ORM dependencies:

- Extend persistence to store `PersonalContext` (projects, goals, commitments, focus) in SQLite (`data/nav_context.db` or alongside `data/nav_memory.db`).
- Preserve the existing `ContextManager` and `DefaultContextManager` interfaces while backing `ContextStore` with SQLite persistence.

### 6.2 Wire `MemoryContextIntegrator` into Runtime Pipeline

In S-NIM-01, rewire the request path:

```text
User Utterance
    │
    ▼
InteractionLayer / FastAPIRuntime
    │
    ▼
ContextManager.get_context(session_id, user_id) ──► Produces NavContext
    │
    ▼
MemoryContextIntegrator.build_snapshot(nav_context, prompt) ──► Produces ContextualSnapshot
    │
    ▼
CognitionCapability.format_prompt(
    base_prompt=prompt,
    context_snapshot=snapshot,
    history=conversation_history
)
    │
    ▼
AIGateway.generate_stream() ──► Token Stream
```

### 6.3 Semantic Indexing Roadmap

- Maintain `SQLiteMemoryRepository` as the primary, auditable, relational system of record.
- Add an optional, pluggable `VectorIndex` interface in S-NIM-01 (or S-NIM-02) that computes embeddings locally (e.g., via Ollama embeddings endpoint or fast local `sentence-transformers`) to complement SQL `LIKE` search with semantic k-NN ranking.

---

## 7. Quality & Verification Evidence

Existing test suites confirm that all memory and context components function reliably in isolation:

- `tests/test_memory.py`: 100% pass on CRUD, keyword search, and SQLite edge cases.
- `tests/test_s13_memory_intelligence.py`: 100% pass on semantic defaults, lifecycle `supersede()`, and contradiction detection.
- `tests/test_s14_memory_context_integration.py`: 100% pass across all 8 integration scenarios (importance weighting, confidence filtering, provenance tracking, fallback resiliency).
- `tests/context/test_default_manager.py`: 100% pass on context manager contracts and personal context modifications.

The foundation is fully functional; the required task in S-NIM-01 is integration into the runtime execution path.