# ADR-0026: Hybrid Multi-Device Topology & Device Node Identity

## Status
Proposed (S-NIM-02)

## Date
2026-12-10

## Context
NAV v-nim-01 operated as a single-instance runtime using a static shared API token. To support laptop and Android nodes without fragmenting NAV into separate identities, a cryptographically sound multi-device node architecture is required.

## Decision
1. Establish Private NAV Core as the authoritative identity and synchronization coordinator.
2. Introduce a `DeviceRegistry` managing unique `device_id`, device types (`desktop`, `android`, `web_dev`), cryptographic device tokens, and authorization states (`pending`, `active`, `revoked`).
3. Implement a single-use, time-bounded pairing challenge handshake for enrolling new devices.
4. Enforce instant revocation at the API gateway layer for all authenticated endpoints.

## Consequences
- No hardcoded shared tokens in multi-device deployments.
- Revoked devices are immediately barred from Core persistence and synchronization.
- Requires SQLite storage for device metadata on NAV Core.
