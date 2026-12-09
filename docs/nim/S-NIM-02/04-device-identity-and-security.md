# S-NIM-02: Device Identity, Pairing, Credentials & Revocation

## 1. Architectural Foundation (ADR-0026)
Multi-device continuity requires unambiguous identity for every node interacting with the Private NAV Core. Device identity is decoupled from ephemeral network addresses and grounded in cryptographically generated device records, paired using time-bounded challenge handshakes.

---

## 2. Pairing Lifecycle

```text
User (Core Console/Web)         Device Node (Desktop/Android)           Private NAV Core
         │                                    │                                  │
         │─── 1. Request Pairing Challenge ───┼─────────────────────────────────►│
         │       POST /api/v1/devices/pairing-challenges                         │
         │                                    │                                  │
         │◄── 2. Challenge Code (e.g. 849201) ┼──────────────────────────────────│
         │       (Valid for 300 seconds)      │                                  │
         │                                    │                                  │
         │─── 3. User Enters Challenge Code ─►│                                  │
         │       in Edge Node UI              │                                  │
         │                                    │─── 4. Claim Pairing Challenge ──►│
         │                                    │       POST /api/v1/devices/claim │
         │                                    │       {challenge_code, name, type}
         │                                    │                                  │
         │                                    │◄── 5. Return Device Credentials ─│
         │                                    │       {device_id, token, expires}│
         │                                    │                                  │
         │                                    │─── 6. Authenticated Requests ───►│
         │                                    │       Authorization: Bearer <tok>│
```

---

## 3. Cryptographic Token Lifecycle & Storage
- Device IDs follow structured prefixes (`dev_des_<hex12>`, `dev_and_<hex12>`).
- Pairing tokens use high-entropy CSPRNG tokens (`nav_dev_<hex48>`), hashed using SHA-256 before storage in SQLite.
- Tokens have explicit expiration timestamps and update `last_seen_at` on every authenticated request.

---

## 4. Revocation & Sx1 Security Enforcement
When an administrator revokes a device via `DELETE /api/v1/devices/{device_id}`:
1. The device record is transitioned immediately to `DeviceStatus.REVOKED`.
2. All active tokens for the device are invalidated.
3. Subsequent requests from that device are immediately rejected with `403 Forbidden`.
4. Sx1 `SecurityService` denies access to sensitive capabilities or synchronization endpoints for revoked actors.