# S-NIM-02: Current State Reconciliation & Architectural Audit

## 1. Executive Summary
This document provides the foundational engineering reconnaissance of NAV at baseline `v-nim-01` (`ab27ecb`). It analyzes the existing runtime, data pipelines, security planes, and storage engines to ensure that S-NIM-02 extensions preserve existing guarantees while establishing a multi-device hybrid runtime.

---

## 2. Mandatory Architectural Reconciliation Inquiries

### 2.1 How does an incoming message currently travel through NAV?
1. **Transport Layer**: Incoming HTTP requests land on `POST /sessions/{session_id}/messages` in `api/routes/conversation.py`.
2. **Security & Authentication Boundary**:
   - `SecurityBoundaryMiddleware` (`api/middleware/security.py`) rejects payloads containing reserved internal keys (`_*`).
   - `get_current_user_token` (`api/middleware/authentication.py`) enforces HTTP Bearer token comparison against `NAV_API_TOKEN` (or fallback `DEFAULT_DEV_TOKEN`).
3. **Session Verification**: The router queries `SessionManager.get_session(session_id)` from `runtime/application_container.py`. If missing, HTTP 404 is returned.
4. **Context Update**: `DefaultContextManager.update_conversation_context(conversation_id=session_id)` increments conversation turn counts in `SQLiteContextStore`.
5. **Memory Interception**: The router calls `CognitionCapability._handle_memory()`. If the prompt matches explicit memory trigger regexes (`remember ...` or `forget ...`), the cognition capability stores/deletes the record in `MemoryService` and returns an immediate response.
6. **Context Enrichment**: `CognitionCapability.enrich_prompt_with_context()` retrieves active personal context (focus, projects, goals, commitments) and calls `MemoryContextIntegrator.build_snapshot()` to retrieve top relevant memories.
7. **Buffer Append**: The user turn is added to the in-memory `sess.buffer` (`ConversationBuffer`).
8. **AI Provider Execution**:
   - In SSE mode (`stream=True`), `AIGateway.generate_stream(ai_req)` yields chunked tokens.
   - In synchronous mode, `AIGateway.generate(ai_req)` executes.
9. **Assistant Turn Ingestion**: The resulting assistant response is appended to `sess.buffer.add_turn(role="assistant", content=reply_text)` and the session is touched.

### 2.2 Where does security authorization happen?
- **Deterministic Security Plane (Sx1)**: Implemented in `core/security/service.py` and enforced via `Orchestrator` (`core/orchestration/orchestrator.py`).
- **Authorization Flow**: Every capability invocation passed to `Orchestrator.dispatch()` evaluates security policies via `SecurityService.authorize(request)`. Untrusted client inputs cannot supply elevated `_actor` or `_security_approved` flags.
- **API Boundary**: `SecurityBoundaryMiddleware` sanitizes JSON request payloads, and `api/middleware/authentication.py` guards all protected API routes.

### 2.3 How is the AI gateway invoked?
`CognitionCapability` holds an instance of `AIGateway` (`core/contracts/ai.py`). When invoked directly or through the conversation router, it packages messages into `AIRequest(messages=[...], temperature=...)` and invokes `ai_gateway.generate()` or `ai_gateway.generate_stream()`.

### 2.4 Where is the model provider selected?
Currently, provider selection is statically configured inside `DefaultAIGateway` (`ai/gateway/default_gateway.py`) based on environment variables (`AI_PROVIDER`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_BASE_URL`). No dynamic runtime routing or privacy-aware target dispatching currently exists.

### 2.5 Where are conversation turns stored?
Conversation turns are stored exclusively in volatile memory within `ConversationBuffer._turns` (`runtime/conversation_buffer.py`), attached to `SessionState.buffer` in `SessionManager._sessions`.

### 2.6 Which stores persist across restarts?
1. **Semantic Memory**: `SQLiteMemoryRepository` (`capabilities/memory/sqlite_repo.py`) persists memories to `data/nav_memory.db`.
2. **Context Store**: `SQLiteContextStore` (`core/context/sqlite_store.py`) persists users, sessions metadata, conversation summaries, projects, goals, commitments, and focus to `data/nav_context.db`.
3. **Volatile Stores (Lost on restart)**:
   - `SessionManager._sessions` (active session objects).
   - `ConversationBuffer._turns` (raw user and assistant turns).

### 2.7 Which data is user-specific?
- `SQLiteContextStore`: Tables `users`, `projects`, `goals`, `commitments`, and `current_focus` partition data by `user_id`.
- `SQLiteMemoryRepository`: Tagged with `user` and caller metadata, but currently lacks strict database-level foreign keys on `user_id`.
- `SessionState`: Contains a `user_id` attribute.

### 2.8 How is context assembled?
Context assembly is orchestrated by `CognitionCapability.enrich_prompt_with_context()`:
1. `DefaultContextManager.get_context(session_id, user_id)` loads personal context from `SQLiteContextStore`.
2. `MemoryContextIntegrator.build_snapshot()` retrieves up to 5 semantically relevant memories via `MemoryService`.
3. Context blocks (`[User Personal Context]`, `[Relevant Memories]`) are prepended as a structured system prefix before the raw user utterance.

### 2.9 Which components are safe to reuse for device-local execution?
- `ConversationBuffer`: Safe for bounded token pruning on edge devices.
- `MemoryService` & `SQLiteMemoryRepository`: Reusable for local encrypted device memory caches.
- `DefaultContextManager` & `SQLiteContextStore`: Reusable for local context replicas.
- `CognitionCapability`: Reusable for local reasoning if wired to a local AI gateway.
- `SecurityService` (Sx1): Mandatory on both Core and Edge nodes; deterministic rules run locally without server dependencies.

### 2.10 Which contracts need extension?
1. `core/contracts/ai.py`: Needs execution context metadata (privacy classification, resource constraints, target preference).
2. `runtime/session_manager.py`: Requires integration with a persistent conversation ledger store.
3. `core/contracts/`: Needs new contracts for `DeviceIdentity`, `DeviceRegistration`, `OutboxOperation`, `SyncPackage`, and `ExecutionTarget`.

### 2.11 What currently prevents desktop and Android continuity?
1. **Lack of Durable Conversation Ledger**: Turning off or restarting NAV Core wipes turn history.
2. **Lack of Device Node Identity**: Authentication uses a single global token (`NAV_API_TOKEN`); devices cannot be uniquely identified, paired, or revoked.
3. **No Synchronization Engine**: No outbox, revision tracking, or conflict reconciliation mechanism exists between separate nodes.
4. **Hardcoded Gateway Assumption**: Cognition assumes a single central AI gateway rather than an adaptive local/remote execution provider.

### 2.12 What is required for secure offline synchronization?
1. Device-local encrypted SQLite storage for turns, context, and outbox operations.
2. Globally unique UUIDv4 / ULID turn and operation identifiers.
3. Durable outbox queue recording all offline mutations with monotonic revision numbers.
4. Private Core synchronization endpoint that validates device authorization, checks revocation status, deduplicates operations idempotently, and applies deterministic conflict resolution.

---

## 3. Deep-Dive on Specific Handover Concerns

### 3.1 SQLite Concurrency & Connection Ownership Review
- **Issue**: `SQLiteMemoryRepository` uses `sqlite3.connect(..., check_same_thread=False)` with a single shared connection instance (`self._conn`), while `SQLiteContextStore` creates a fresh connection per method call (`with self._get_connection() as conn:`).
- **Concurrency Risk**: Under concurrent async requests (e.g., SSE streaming + background sync), a single shared `sqlite3.Connection` without mutex locking can suffer `sqlite3.OperationalError: database is locked` or internal cursor corruption.
- **Architectural Resolution for S-NIM-02**:
  - Adopt a unified, thread-safe connection management pattern with WAL mode enabled (`PRAGMA journal_mode=WAL;`, `PRAGMA busy_timeout=5000;`).
  - Use scoped connection context managers or dedicated synchronization locks around SQLite transactions across all repositories.

### 3.2 Authentication & Device Credential Lifecycle
- **Issue**: `DEFAULT_DEV_TOKEN = "nav-dev-secret-token"` in `api/middleware/authentication.py` is a single static shared secret.
- **Architectural Resolution for S-NIM-02**:
  - Maintain backward compatibility for local development, but introduce a cryptographic `DeviceRegistry` and per-device Bearer token verification.
  - Device tokens must be derived from cryptographically random secrets, bound to `(device_id, user_id, public_key, permissions)`, and checkable against an instant revocation list.

### 3.3 Conversation Persistence vs. Bounded Context Distinction
- **Issue**: Risk of conflating durable historical storage with model context window assembly.
- **Architectural Resolution for S-NIM-02**:
  - **Persistent Conversation Ledger (`SQLiteConversationLedger`)**: Authoritative, durable turn-by-turn history of every conversation, partitioned by `conversation_id`, `user_id`, and `device_id`.
  - **Conversation Buffer (`ConversationBuffer`)**: Ephemeral, bounded sliding-window token budget manager used strictly during cognitive prompt construction.
  - When loading a session, `SessionManager` hydrates the `ConversationBuffer` from the tail of the persistent ledger.
