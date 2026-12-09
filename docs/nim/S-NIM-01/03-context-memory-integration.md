# S-NIM-01: Context & Memory Runtime Integration

## 1. SQLite-Backed Persistent Context Store
Implemented in `core/context/sqlite_store.py`:
- Backed by standard library SQLite database at `data/nav_context.db`.
- Persists `UserContext`, `SessionContext`, `ConversationContext`, and `PersonalContext` (Projects, Goals, Commitments, Current Focus).
- Provides multi-user isolation by indexing all personal records by `user_id`.

## 2. Cognition Capability Context Enrichment (v0.3.0)
- `CognitionCapability` enriches user prompts by fetching active focus, projects, and relevant semantic memories from `MemoryService`.
- Formats context snapshot into a deterministic prompt prefix:
  `[User Personal Context]`
  `Current Focus: ...`
  `Active Project: ...`
  `[Relevant memories from previous conversations]`
  `...`
  `[User Utterance]`
  `...`
