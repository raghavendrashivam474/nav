# S-NIM-01: Security & Trust Boundary Verification

## 1. Trust Boundary Enforcement
- Implemented in `api/middleware/security.py`.
- Strips and rejects any request containing underscore-prefixed fields (`_actor`, `_security_approved`).
- Actors are synthesized exclusively server-side based on authenticated session context.

## 2. Schema Strictness
- All Pydantic request models enforce `model_config = ConfigDict(extra="forbid")`.

## 3. Adversarial Isolation Test Coverage
- Verified in `tests/security/test_context_adversarial.py`:
  - `test_cross_session_context_isolation`: Verifies Session A utterances never bleed into Session B.
  - `test_cross_user_context_isolation`: Verifies User A's private projects/focus never appear in User B's context.
  - `test_context_adversarial_injection_payload_in_context`: Verifies prompt injection payloads stored inside project metadata cannot break prompt boundaries.
