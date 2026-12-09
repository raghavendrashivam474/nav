# S-NIM-02: Outbox Delta Synchronization & Conflict Resolution

## 1. Synchronization Architecture (ADR-0029)
Offline continuity requires a robust outbox pattern and domain-specific conflict resolution that eliminates split-brain corruption across edge devices.

```text
+------------------------------------+             +----------------------------------+
| Edge Outbox Queue                  |             | Private NAV Core                 |
|                                    |             |                                  |
| 1. Enqueue Local Mutation          |             |                                  |
|    (Turn, Session, Memory, Focus)  |             |                                  |
| 2. Sync Trigger (Timer / Online)   |             |                                  |
|    POST /api/v1/sync/batch =======>|============>| 3. Authenticate Device           |
|                                    |             | 4. Deduplicate via Idempotency Log|
|                                    |             | 5. Apply Domain Conflict Policy  |
|                                    |             | 6. Append to Server Deltas Log   |
|                                    |             | 7. Return Acknowledged IDs +     |
| 8. Purge Acknowledged Operations   |<============|    Inbound Peer Deltas           |
| 9. Apply Inbound Peer Deltas       |             |                                  |
+------------------------------------+             +----------------------------------+
```

---

## 2. Domain-Specific Conflict Resolution Policies
1. **Conversation Turns**: Append-only log. Turns from different devices are ordered deterministically by ISO-8601 UTC timestamp and UUID.
2. **Conversation Sessions**: Last-Write-Wins (LWW) on metadata using UTC timestamp; deleted sessions record tombstones.
3. **Semantic Memory**: Additive with key-level LWW reconciliation; explicit `forget` creates durable tombstones.
4. **Personal Context Focus**: Device-scoped priority with LWW on active user focus.