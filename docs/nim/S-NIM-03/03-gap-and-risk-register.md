# S-NIM-03: Document 03 — Gap and Risk Register

## 1. Identified Implementation Gaps

| ID | Area | Gap Description | Impact | Planned Resolution |
|---|---|---|---|---|
| GAP-01 | Desktop UI / API | `ui/src/services/api.ts` hardcodes `nav-dev-insecure-token-change-in-prod` and relative paths (`/api/v1/...`), failing against Tauri or paired device tokens | High | Refactor `api.ts` to use configurable `core_endpoint` and dynamic device bearer token from Tauri IPC / state |
| GAP-02 | Desktop UI / Schema | `ui/src/types/api.ts` expects `turn_count` and `state` on `SessionSummary`, whereas backend `SessionResponse` returns `turns_count` and `status` | High | Align TypeScript interfaces with authoritative FastAPI Pydantic schemas |
| GAP-03 | Desktop Persistence | `src-tauri/src/lib.rs` holds `DeviceConfig` only in a volatile `Mutex` in memory; credentials and endpoint config are lost on restart | High | Persist desktop node config in local application data directory via Rust file/store persistence while keeping raw tokens out of ordinary React state |
| GAP-04 | Desktop Pairing & Sync UI | Desktop UI has no pairing modal/flow, device status indicator, execution mode selector, or sync/offline queue controls | High | Extend Desktop UI with pairing, node status, sync trigger, and offline outbox handling |
| GAP-05 | Android Client | No Android project exists in the repository (only `09-android-node.md` blueprint) | Critical | Author ADR-0030 and build a complete native Kotlin/Jetpack Compose Android project in `android/` |
| GAP-06 | Voice API Exposure | Voice subsystem exists in Python (`interfaces/voice/`) with local hardware & mock providers, but is not exposed via HTTP/API for client nodes | Medium | Expose a clean voice interaction endpoint on Private Core and wire client voice controls |

## 2. Architectural & Operational Risks

| Risk ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| RISK-01 | Schema mismatch between frontend and backend causes silent UI rendering defects | High | Medium | Normalize `SessionSummary` and `MessageTurn` in `ui/src/types/api.ts` and validate with unit/integration tests |
| RISK-02 | Credential exposure in UI state or logs | Medium | High | Keep raw tokens inside Rust `AppState` (Desktop) and `EncryptedSharedPreferences` / Keystore-backed storage (Android); never log raw tokens |
| RISK-03 | Duplicate message submissions during unstable connectivity | Medium | High | Use deterministic UUIDv4 `operation_id` in outbox operations and disable concurrent duplicate sends in UI |
| RISK-04 | Revoked device continues using cached session state | Low | High | Enforce immediate `403` handling on clients to transition device state to `REVOKED` and halt protected API calls |
