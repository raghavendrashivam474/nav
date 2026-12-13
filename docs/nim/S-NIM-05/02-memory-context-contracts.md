# S-NIM-05 — Memory & Context Contracts and Lifecycle Specification

**Programme:** NAV — Initial Manifestation  
**Sprint:** S-NIM-05  
**Document:** 02-memory-context-contracts.md  

---

## 1. Core Contract Boundaries

NAV maintains strict logical and physical separation between three core data planes:
+--------------------------------------------------------------------------------+
| 1. HISTORICAL CONVERSATION LEDGER (core/contracts/ledger.py -> nav_ledger.db) |
| - Append-only records of turns, device attribution, execution metadata. |
| - Never automatically converted to durable personal memory. |
+--------------------------------------------------------------------------------+
| 2. PERSONAL MEMORY SUBSYSTEM (core/contracts/memory.py -> nav_memory.db) |
| - Durable facts, preferences, decisions, goals, commitments. |
| - Explicit lifecycle (Active, Superseded, Archived). |
| - Provenance, confidence, importance, and project attribution. |
+--------------------------------------------------------------------------------+
| 3. ACTIVE CONTEXT (core/contracts/context.py -> nav_context.db) |
| - Ephemeral session, active user preferences, active conversation turns. |
| - PersonalContext: Projects, Goals, Commitments, CurrentFocus. |
| - Assembled per turn into ContextualSnapshot via MemoryContextIntegrator. |
+--------------------------------------------------------------------------------+

text


---

## 2. Memory Record Schema & Metadata Conventions

The existing `MemoryRecord` contract (`key`, `value`, `tags`, `metadata`) is preserved with well-known metadata keys:

| Metadata Key | Allowed Values / Type | Purpose |
|:---|:---|:---|
| `memory_type` | `fact`, `preference`, `decision`, `goal`, `commitment`, `observation`, `instruction`, `temporary` | Semantic classification |
| `importance` | `low`, `normal`, `high`, `critical` | Retrieval weighting |
| `confidence` | `explicit`, `inferred`, `observed`, `imported`, `system` | Provenance quality |
| `provenance` | string (e.g. `explicit_remember`, `user_correction`, `research_retained`) | Source traceability |
| `lifecycle_status` | `active`, `superseded`, `archived` | Lifecycle state |
| `supersedes` | memory key string or `None` | Key of earlier decision superseded by this record |
| `superseded_by` | memory key string or `None` | Key of newer decision replacing this record |
| `project_id` | string (e.g. `aryntra_os`) or `None` | Association to a personal context project |
| `created_at` | ISO-8601 UTC string | Timestamp of record creation |
| `updated_at` | ISO-8601 UTC string | Timestamp of last modification |

---

## 3. Memory Lifecycle Transitions

```text
[ USER UTTERANCE ]
|
v
+--------------+
| Candidate | ---> (Not explicit or rejected by user) ---> Ignored
| Assessment |
+--------------+
| (Explicit remember / save)
v
+--------------+
| ACTIVE | <------------------------------------+
| Memory Record| |
+--------------+ |
| (User update: "We're no longer using X...") | (New replacement record)
v |
+--------------+ |
| SUPERSEDED | ---- links to new record ------------+
| (Historical) |
+--------------+
| (Explicit forget / delete)
v
+--------------+
| DELETED / | ---> Removed from nav_memory.db & excluded from ContextualSnapshot
| INVALIDATED |
+--------------+
```

### Deletion Semantics
- When a user issues a `forget` command, the record is deleted from `SQLiteMemoryRepository`.
- Any derived `ContextualSnapshot` generated in subsequent turns immediately excludes the forgotten key.
- Deletion returns explicit status (`True` if record was found and deleted, `False` otherwise).

---

## 4. Context Budget & Relevance Rules

1. **Context Budgeting:** Context composition must enforce a hard character budget (default: 2,500 characters / ~600 tokens) to prevent prompt bloat.
2. **Project Prioritization:** When a project is recognized in the interaction hint (e.g., "Aryntra OS"), project-attributed decisions and active focus receive top priority over general memories.
3. **Research Evidence Continuity:** When research findings have been retained for a project, they are rendered under a dedicated `[Relevant Research References]` block with provenance and source URLs.
