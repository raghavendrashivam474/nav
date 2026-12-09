# ADR-0029: Outbox-Based Delta Synchronization & Conflict Resolution Policy

## Status
Proposed (S-NIM-02)

## Date
2026-12-10

## Context
Edge devices (Desktop and Android) must operate seamlessly when disconnected from Private NAV Core and reconcile changes without data loss when connectivity is restored.

## Decision
1. Implement a durable local `SyncOutbox` queue on edge nodes.
2. Use idempotent operation processing with UUIDv4 identifiers to prevent duplicate execution upon retries.
3. Adopt domain-specific conflict resolution policies:
   - Conversation turns: Append-only with deduplication.
   - Deletions: Tombstone markers with acknowledged propagation.
   - Personal context & notes: Deterministic version tracking and conflict record preservation.
4. Bar revoked devices from synchronization endpoints.

## Consequences
- Reliable offline-first user experience.
- Resilient against network drops and restart recovery during sync batches.
