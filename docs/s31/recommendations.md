# S31 Engineering Recommendations (S31.11)

All recommendations in this document are directly derived from the verified findings of Sprint S31. No recommendation represents an authorized code change until reviewed and approved by the Project Owner.

---

## 1. Category Breakdown

```
+----------------------------------------------------------------------------+
| RECOMMENDATION TAXONOMY |
+----------------------+-----------------------------+-----------------------+
| Required Corrections | Architectural Improvements | Missing Foundations |
| (Immediate hygiene & | (ADR-gated evolutions for | (Gaps requiring new |
| type/doc fixes) | subsystem connectivity) | abstractions) |
+----------------------+-----------------------------+-----------------------+
| Deferred | Research Candidates | No-Action |
| Opportunities | (NAV-RDB-01, external mesh) | (Subsystems to leave |
| (Multi-device, Sx2) | | untouched) |
+----------------------+-----------------------------+-----------------------+
```

---

## 2. Itemized Recommendations

### 2.1 Required Corrections (Immediate Engineering Hygiene)
*Recommended for execution prior to or as part of next sprint setup:*
1. **Fix Decision Engine Type Safety (TD-001):** Add an explicit null check on `gateway` before invoking `generate()` in `capabilities/decision/engine.py` (Line 212) and type-annotate helper returns.
2. **Resolve Residual Ruff Linting Errors (TD-002):** Apply autofixes for import sorting and typing imports in `capabilities/action/` and `core/contracts/action.py`.
3. **Resolve Duplicate ADR Numbering (TD-003):** Renumber `0006-s18-human-control.md` to prevent confusion with `0006-personal-context-model.md`.
4. **Fix README Path Inconsistencies (TD-004):** Correct links from `core/ai/` to `ai/` and `docs/sx1/` to `docs/sx1.1/`–`docs/sx1.f/`, and strip unresolved `<!-- VERIFY -->` markers.
5. **Update LICENSE (TD-005):** Append full Apache License 2.0 text to `LICENSE`.
6. **Synchronize Packaging Metadata (TD-006):** Update `pyproject.toml` version to `2.7.0` and align mypy target version with Python 3.13.
7. **Clean Untracked Artifacts (TD-008):** Remove `.demo_s7_memory.db` and add `*.db` to `.gitignore`.

---

### 2.2 Architectural Improvements (Requires ADR & Approval)
*High-leverage evolutions to connect existing modular capabilities:*
1. **Observation → Memory Integration Bridge (Candidate S32a):**
   - *Rationale:* S30 Observation currently discards verified observations at invocation end. An integration bridge allows durable recording into `SQLiteMemoryRepository`.
   - *Requirement:* Formulate ADR detailing storage representation, indexing tags, expiration, and conflict handling.
2. **Observation → Reasoning Feedback Integration (Candidate S32b):**
   - *Rationale:* `ReasoningInputType.OBSERVATION` exists in S27 contracts but lacks an active producer. Connecting S30 to S27 completes the reflection loop.
   - *Requirement:* Formulate ADR detailing feedback limits, recursion depth guards, and failure handling.
3. **Cognitive Pipeline Orchestration Service:**
   - *Rationale:* S23 through S30 exist as discrete tools. An orchestration workflow layer can bind them into an end-to-end cognitive sequence for complex user tasks.
   - *Requirement:* Formulate ADR incorporating human-in-the-loop approval gates (Sx1).

---

### 2.3 Missing Foundations
1. **Durable Context Storage:**
   - `core/context/store.py` is in-memory only. User goals, conversation turns, and focus states are lost on restart.
   - *Proposal:* Design a SQLite-backed `ContextStore` implementing the existing `ContextManager` interface.
2. **Cognitive Audit Trail:**
   - S26–S30 intermediate execution artifacts are ephemeral. A persistent audit store for cognitive traces would significantly enhance debuggability and explainability.

---

### 2.4 Deferred Opportunities (Locked Scope)
1. **Sx2 Security Evolutions:** All 10 items in `docs/Sx2-Future-Security-Evolution.md` (cryptographic tokens, multi-device authority, sandboxing) remain locked until future security campaign authorization.
2. **Multi-Device Sync / Mesh Distribution:** `core/environment/` models exist, but network synchronization remains deferred.

---

### 2.5 Research Candidates
1. **NAV-RDB-01 (Database & Vector Store Research):**
   - Preserve RushDB / pgvector / graph database exploration as a **strictly isolated research track**.
   - Do not merge into active capability development until concrete performance or relationship querying requirements demand it.

---

### 2.6 No-Action Recommendations (Preserve As-Is)
1. **Do NOT Modify Core Contracts of S23–S30:** All contracts are frozen, typed, immutable (`MappingProxyType`), and regression-tested (1096 tests passing).
2. **Do NOT Reopen Sx1 Security Architecture:** Security policies, actor identities, and fail-closed orchestrator boundaries are fully verified and stable.
