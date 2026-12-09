# ADR-0027: Persistent Conversation Ledger & Session Hydration

## Status
Proposed (S-NIM-02)

## Date
2026-12-10

## Context
In v-nim-01, conversation turns were stored only in memory within `ConversationBuffer`. When NAV Core or the client restarted, turn history was lost even though semantic memories and personal context persisted in SQLite.

## Decision
1. Implement a persistent conversation ledger in SQLite (`conversations` and `conversation_turns` tables).
2. Maintain strict separation between the persistent ledger (authoritative audit log) and `ConversationBuffer` (bounded sliding-window prompt assembler).
3. On session instantiation, hydrate `ConversationBuffer` with the latest turns from the durable ledger up to the token/turn limit.
4. Record turns with immutable turn IDs, timestamps, device provenance, and completion statuses.

## Consequences
- Conversations survive server restarts.
- Memory consumption remains bounded because full histories are not kept in RAM.
- API backwards compatibility is preserved.
