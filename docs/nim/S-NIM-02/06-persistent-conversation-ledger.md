# S-NIM-02: Persistent Conversation Ledger & Session Hydration

## 1. Core Abstraction (ADR-0027)
S-NIM-02 establishes a durable, append-only SQLite conversation ledger (`SQLiteLedgerRepository`) separate from the bounded, sliding-window `ConversationBuffer`.

## 2. Separation of Concerns
- **Conversation Ledger (`ledger.db`)**: Authoritative, persistent record of every turn across all sessions, indexed by `turn_id`, `session_id`, `device_id`, and `created_at`.
- **Conversation Buffer (`ConversationBuffer`)**: Ephemeral, in-memory sliding window (e.g., last 10 turns) injected into prompt context during active cognitive cycles.

## 3. Hydration Lifecycle & Pagination
- When a user resumes an existing session on any device, the node queries `SQLiteLedgerRepository.get_turns(session_id, limit=N)`.
- The `HydrationService` projects historical turn records into `ConversationTurn` objects and loads them into `ConversationBuffer`.
- Multi-device origin tracking ensures every turn retains attribution to the device and timestamp where it was authored.