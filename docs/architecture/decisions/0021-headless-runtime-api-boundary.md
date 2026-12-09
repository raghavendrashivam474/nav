# ADR-0021: Headless Runtime API & Trust Boundary

## Status
Accepted

## Context
NAV v2.9 operated as a local Python library and CLI tool. To manifest NAV across desktop, web, and mobile clients, an application entrypoint and network transport layer are required. Introducing network communication creates a new attack surface (CSWSH, CSRF, parameter injection of internal security keys).

## Decision
1. Implement a headless Python runtime using **FastAPI** and **Uvicorn** (`main.py` entrypoint).
2. Establish a strict network trust boundary:
   - All inbound JSON requests are validated against Pydantic schemas with `extra="forbid"`.
   - All underscore-prefixed keys (`_*`) are stripped at the deserialization boundary to prevent client-side forgery of internal security flags (e.g. `_security_approved`).
   - Authentication is enforced via local session tokens and strict CORS origin validation.
3. The runtime wraps `InteractionLayer`, `Orchestrator`, `SecurityService`, and `CapabilityRegistry` without altering their internal contracts.

## Consequences
- **Positive**: Clean separation of frontend presentation from backend cognition; airtight security posture against network-originated attacks.
- **Negative**: Adds FastAPI and Uvicorn runtime dependencies to `pyproject.toml`.
