# S-NIM-00 Deliverable 10: Architecture Decisions Summary (ADR Log)

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Lead Systems Architect  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Overview

This document summarizes the formal Architecture Decision Records (ADRs) formulated during Sprint S-NIM-00. All ADRs follow the repository convention and are committed under `docs/architecture/decisions/`.

| ADR ID | Title | Status | Scope |
| :--- | :--- | :--- | :--- |
| **ADR-0021** | Headless Runtime API & Trust Boundary | Accepted | FastAPI application entrypoint, Pydantic schemas, parameter sanitization, session security. |
| **ADR-0022** | Async Token Streaming & Conversation Runtime | Accepted | AIGateway streaming extension, Ollama NDJSON async client, SSE streaming, multi-turn history. |
| **ADR-0023** | Memory and Context Runtime Integration | Accepted | Wiring S12 Context & S14 MemoryIntegrator into Cognition prompt assembly, SQLite context persistence. |
| **ADR-0024** | Cross-Platform Tauri v2 + React Presentation Layer | Accepted | Decoupled client architecture, Tauri v2 desktop shell, React/Tailwind UI, zero logic in frontend. |
| **ADR-0025** | Sentence-Chunked Streaming Voice Synthesis | Accepted | Client VAD capture, buffer-returning neural TTS, sentence-chunked pipeline, barge-in cancellation. |

---

## 2. Decision Interdependence Matrix

```text
┌───────────┐        ┌───────────┐
│ ADR-0021  ├───────►│ ADR-0024  │
│ Headless  │        │ Tauri/UI  │
│ Runtime   │        └─────▲─────┘
└─────┬─────┘              │ (Consumes Streams)
      │                    │
      ├────────────────────┼────────────────────┐
      ▼                    ▼                    ▼
┌───────────┐        ┌───────────┐        ┌───────────┐
│ ADR-0022  │        │ ADR-0023  │        │ ADR-0025  │
│ Streaming │        │ Context & │        │ Realtime  │
│ Gateway   │        │ Memory    │        │ Voice     │
└───────────┘        └───────────┘        └───────────┘
```

---

## 3. Compliance and Verification Strategy

1. **Sx1 Security Invariants**: ADR-0021 and ADR-0024 guarantee that no direct model-to-execution pathways exist and that all network requests are strictly sanitized and authenticated.
2. **Capability Reuse**: All ADRs preserve existing capability contracts (S1–S30) without modifying their core APIs.
3. **Quality Gates**: All new runtime and client features introduced in S-NIM-01 under these ADRs must include dedicated automated unit and integration tests passing `ruff`, `mypy`, and `pytest`.