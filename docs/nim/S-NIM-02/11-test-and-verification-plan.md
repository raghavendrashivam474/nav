# S-NIM-02: Test and Verification Plan

## 1. Quality Gates & Thresholds
Every epic and release candidate must pass all non-negotiable verification gates:
- **Linting & Code Quality**: `ruff check .` passes with zero errors.
- **Type Safety**: `mypy .` passes in strict mode with zero type errors.
- **Unit & Integration Regression**: `pytest` passes all test suites across the repository.

## 2. Sprint S-NIM-02 Multi-Device Verification Matrix
1. **Device Identity & Token Auth (`test_s_nim_02_device_identity.py`)**:
   - Pairing challenge creation, expiration, and single-use claiming.
   - Token hashing, verification, and expiration validation.
   - Device status query and administrative revocation lockout.
2. **Conversation Ledger & Hydration (`test_s_nim_02_ledger.py`)**:
   - Schema creation and index verification for `sessions` and `conversation_turns`.
   - Append-only turn ingestion with multi-device attribution.
   - Session hydration into `ConversationBuffer` with chronological pagination.
3. **Adaptive Execution Routing (`test_s_nim_02_adaptive_router.py`)**:
   - Strict `LOCAL_ONLY` privacy constraint enforcement (no remote dispatch).
   - Core health check and graceful fallback to local Ollama/edge provider.
   - Sx1 security action gating (`ALLOW`, `DENY`, `PENDING_APPROVAL`).
4. **Outbox Synchronization & Idempotency (`test_s_nim_02_sync.py`)**:
   - Local FIFO queue lifecycle and acknowledgment purging.
   - Core deduplication using processed operation hashes.
   - Multi-device delta distribution and peer fan-out.
   - Immediate sync rejection upon device revocation.