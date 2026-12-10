# S-NIM-03: Security and Privacy Verification Report

## 1. Executive Summary & Trust Boundaries
Sprint S-NIM-03 integrated multiple peripheral nodes (Desktop web/Tauri client, native Android Kotlin client, and local voice pipeline) with NAV Core. In accordance with **ADR-0021** (Multi-Device Authentication & Trust Boundary) and **ADR-0026** (Device Identity & Lifecycle State Machine):
- All edge nodes are treated as untrusted until enrolled via an out-of-band cryptographic challenge-claim handshake.
- NAV Core strictly controls the session lifecycle, state convergence, and persistence.
- Device identity is verified cryptographically via high-entropy bearer tokens, with SHA-256 token hashes persisted in durable SQLite storage.
- Turn ledger records retain immutable device provenance (`device_id`).

---

## 2. Security Invariants & Verification Results

| Security Invariant | Requirement | Verification Mechanism | Status |
| :--- | :--- | :--- | :--- |
| **SEC-01: Zero-Trust Route Access** | All protected routes require a valid Bearer token; unauthenticated calls are rejected with HTTP 401. | `tests/test_s_nim_03_security.py::test_unauthenticated_access_rejection` | **PASSED** |
| **SEC-02: Token Integrity & Anti-Forgery** | Forged, malformed, or tampered tokens are rejected with HTTP 401/403. | `tests/test_s_nim_03_security.py::test_forged_and_tampered_token_rejection` | **PASSED** |
| **SEC-03: Challenge Expiration & Anti-Replay** | Pairing codes expire after TTL and cannot be claimed more than once. Concurrent claims are rejected. | `tests/test_s_nim_03_security.py::test_pairing_challenge_expiration_and_single_use` | **PASSED** |
| **SEC-04: Instant Access Revocation** | When a device is marked `REVOKED`, subsequent API requests are rejected immediately (HTTP 403) without token grace periods. | `tests/test_s_nim_03_security.py::test_instant_revocation_enforcement` | **PASSED** |
| **SEC-05: Ledger Provenance & Device Isolation** | Conversation turns record the exact `device_id` of the sending node in the SQLite ledger; client-spoofed device headers are ignored. | `tests/test_s_nim_03_security.py::test_device_provenance_and_ledger_isolation` | **PASSED** |

---

## 3. Cryptographic and Storage Architecture

### 3.1 Credential Derivation & Storage
- **Pairing Codes**: Generated via `secrets.token_hex(4).upper()` (8 hexadecimal uppercase characters), with a default 300s TTL.
- **Node Bearer Tokens**: Issued upon claim via `nav_tok_{secrets.token_urlsafe(32)}` (~256 bits of cryptographic entropy).
- **Persistence**: Plaintext tokens are returned to the client once at enrollment and are never stored on the server. The server stores only deterministic SHA-256 hashes (`hashlib.sha256(raw_token.encode("utf-8")).hexdigest()`) in `SQLiteDeviceRepository`.

### 3.2 Client-Side Credential Protection
- **Desktop (Tauri/Browser)**: Persisted in `localStorage` scoped to the origin `tauri://localhost` or `http://localhost:5173`.
- **Android**: Stored in private `EncryptedSharedPreferences` / application-private sandbox via `CredentialStore.kt`.
- **Root/Admin Dev Fallback**: Secured by environment variable `NAV_API_TOKEN` and verified using constant-time string comparison (`secrets.compare_digest`).

---

## 4. Privacy & Data Minimization
1. **Local-First Audio Processing**: Audio recorded in the Desktop UI is sent directly to NAV Core's local Whisper STT engine over localhost/LAN. No raw voice data is uploaded to third-party cloud providers.
2. **Metadata Sanitization**: Turn payloads stored in `ledger_turns` record only `turn_id`, `session_id`, `role`, `content`, `created_at`, `device_id`, and `token_count`. Client system details remain local to the device.
