# Persistence & Memory Architecture Assessment (S31.4)

## 1. Executive Summary

NAV currently maintains a hybrid, segmented persistence model:

- Long-term key-value storage, investigation histories, and work task states are backed by separate SQLite database files.
- Contextual state (`ContextStore`) and cognitive evaluation layers (`S23`–`S30`) operate purely in memory and do not persist across process executions.

---

## 2. Storage Subsystem Inventory

| Subsystem | Storage Mechanism | Physical Target | Schema Table | Retention Lifecycle |
| :--- | :--- | :--- | :--- | :--- |
| **Memory Capability** (`capabilities/memory/`) | SQLite (`SQLiteMemoryRepository`) | `data/nav_memory.db` | `memories` | Durable across sessions `[VERIFIED]` |
| **Research Investigation** (`capabilities/research/`) | SQLite (`SQLiteInvestigationRepository`) | `data/nav_investigations.db` | `investigations` | Durable across sessions `[VERIFIED]` |
| **Work Execution** (`capabilities/work/`) | SQLite (`SQLiteWorkRepository`) | `data/nav_work.db` | `work` | Durable across sessions `[VERIFIED]` |
| **Context Management** (`core/context/`) | In-Memory Dictionary (`ContextStore`) | RAM only | None | Ephemeral (Lost on restart) `[VERIFIED]` |
| **Evidence Store** (`capabilities/evidence/`) | In-Memory Dictionary (`EvidenceStore`) | RAM only | None | Ephemeral (Lost on restart) `[VERIFIED]` |
| **Cognitive Pipeline (`S23`–`S30`)** | In-Memory Dataclasses | RAM only | None | Ephemeral (Invocation-scoped) `[VERIFIED]` |

---

## 3. Database Schema Verification

### 3.1 `memories` Table (`data/nav_memory.db`)

```sql
CREATE TABLE IF NOT EXISTS memories (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    tags       TEXT NOT NULL DEFAULT '[]',
    metadata   TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

- **Semantic Analysis:** Clean key-value store with JSON-serialized tags and metadata.
- **Current State:** Table exists; verified row count = `0` in production target.

### 3.2 `work` Table (`data/nav_work.db`)

```sql
CREATE TABLE IF NOT EXISTS work (
    work_id          TEXT PRIMARY KEY,
    objective        TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'pending',
    current_step_id  TEXT,
    project_id       TEXT,
    goal_id          TEXT,
    investigation_id TEXT,
    tags             TEXT NOT NULL DEFAULT '[]',
    data             TEXT NOT NULL DEFAULT '{}',
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);
```

- **Semantic Analysis:** Supports multi-step task tracking, project association, and step status.

### 3.3 `investigations` Table (`data/nav_investigations.db`)

```sql
CREATE TABLE IF NOT EXISTS investigations (
    investigation_id TEXT PRIMARY KEY,
    title            TEXT NOT NULL,
    objective        TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'new',
    project_id       TEXT,
    goal_id          TEXT,
    tags             TEXT NOT NULL DEFAULT '[]',
    data             TEXT NOT NULL DEFAULT '{}',
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);
```

---

## 4. Architectural Boundaries & Deficiencies

### 4.1 Cognitive Ephemerality
None of the artifacts produced by `S23`–`S30` (`ExternalInformationResult`, `Evidence`, `Finding`, `ComparisonResult`, `ReasoningResult`, `DecisionResult`, `ActionResult`, `ObservationResult`) are written to durable storage:

- An observation made in `S30` is discarded once the request completes.
- Decisions reached in `S28` leave no audit trail in SQLite unless the caller explicitly serializes the data into `MemoryService` or `WorkService`.

### 4.2 In-Memory Context Boundary
The unified context plane (`core/context/store.py`) relies entirely on an in-memory dictionary. Active conversation turns, current focus, and session contexts do not survive application restart.

### 4.3 Stray Root Database File
A stray database file `.demo_s7_memory.db` exists in the repository root (`12 KB`). This is an untracked development artifact from historical demo runs and should be added to `.gitignore`.