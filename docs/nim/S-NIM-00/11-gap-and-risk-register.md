# S-NIM-00 Deliverable 11: Comprehensive Gap & Risk Register

**Sprint**: S-NIM-00 — Initial Manifestation Architecture & Feasibility Assessment  
**Status**: APPROVED  
**Author**: Risk & Governance Architecture  
**Date**: 2025-03-30  
**Baseline Commit**: `37d598c1bcf90b28dccd01f1584c74ee7e3b62fe` (`v2.9`)

---

## 1. Executive Summary

This register consolidates all identified architectural, functional, security, and operational gaps discovered across the NAV codebase during Sprint S-NIM-00. Each gap is evaluated with severity, likelihood, technical consequence, and an explicit, verifiable mitigation mapped to Sprint S-NIM-01 or subsequent sprints.

---

## 2. Technical Gap Register

| Gap ID | Subsystem | Description of Gap | Severity | Target Sprint | Mitigation Strategy |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GAP-01** | Application Runtime | No single application entrypoint (`main.py` / `app.py`) exists in baseline. NAV was run via root test scripts (`demo_s*.py`). | HIGH | S-NIM-01 | Implement `main.py` launching a FastAPI/Uvicorn server initializing `Orchestrator`, `InteractionLayer`, `ContextManager`, and `SecurityService`. |
| **GAP-02** | Conversation Continuity | `CognitionCapability` does not pass multi-turn conversation history to LLM prompts, causing conversational amnesia. | CRITICAL | S-NIM-01 | Implement sliding-window `ConversationHistory` buffer in runtime with token budgeting and inject turns into LLM prompt structure. |
| **GAP-03** | Token Streaming | `AIGateway` lacks streaming methods; `OllamaProvider` hardcodes `"stream": False`. | HIGH | S-NIM-01 | Implement `generate_stream()` in `AIGateway` and async NDJSON stream in `OllamaProvider`; expose via Server-Sent Events (SSE). |
| **GAP-04** | Context Integration | `MemoryContextIntegrator` (S14) and `DefaultContextManager` (S12) exist but are not connected to `CognitionCapability`. | HIGH | S-NIM-01 | Rewire interaction pipeline so `NavContext` and `ContextualSnapshot` are generated and formatted into cognitive prompts. |
| **GAP-05** | Context Volatility | `ContextStore` stores user projects, goals, and focus only in volatile in-memory dicts. | MEDIUM | S-NIM-01 | Add SQLite persistence for `PersonalContext` (`data/nav_context.db`), preserving existing `ContextStore` contracts. |
| **GAP-06** | Voice Latency | Audio recording uses fixed 8.0s blocking wait; TTS waits for complete LLM response before synthesizing. | HIGH | S-NIM-01 | Add client-side VAD/PTT capture and sentence-chunked streaming TTS synthesis (<1.5s TTFA). |
| **GAP-07** | Voice Remoting | `Pyttsx3TTS` plays directly through host OS speaker and returns empty byte buffer (`b""`), preventing remote UI playback. | HIGH | S-NIM-01 | Add buffer-returning neural TTS provider (Piper ONNX / WAV stream) while keeping `Pyttsx3TTS` for offline CLI tests. |
| **GAP-08** | Client Surface | Manifestation renderer is limited to terminal ASCII block frames (`TerminalPresenceRenderer`). | HIGH | S-NIM-01 | Build modern React + TypeScript + Tailwind UI client (Tauri desktop shell + browser PWA) rendering `PresenceFrame`. |
| **GAP-09** | API Trust Boundary | Potential risk of untrusted client payloads passing internal security keys (`_security_approved`, `_actor`). | CRITICAL | S-NIM-01 | Enforce strict Pydantic schemas (`extra="forbid"`) and strip all `_*` keys at the API deserialization boundary (ADR-0021). |
| **GAP-10** | External SSRF | `UrlFetcher` allows requests to loopback / private RFC1918 IPs. | MEDIUM | S-NIM-01 | Add DNS validation and private IP filtering in `UrlFetcher` before making outbound HTTP connections. |

---

## 3. Architecture Risk Assessment & Matrix

```text
     ▲
     │  [GAP-09: API Trust Boundary]           [GAP-02: Conversation Amnesia]
CRIT │
     │  [GAP-06: Voice Latency]                [GAP-03: No Token Streaming]
HIGH │  [GAP-07: Voice Remoting]               [GAP-04: Unwired Context]
     │  [GAP-01: No App Entrypoint]            [GAP-08: No GUI Surface]
MED  │  [GAP-10: SSRF in Fetcher]              [GAP-05: Context Volatility]
     │
LOW  │
     └─────────────────────────────────────────────────────────────────►
               LOW                    MEDIUM                    HIGH
                                    LIKELIHOOD
```

---

## 4. Operational & Implementation Risks for S-NIM-01

| Risk ID | Risk Description | Consequence | Mitigation |
| :--- | :--- | :--- | :--- |
| **RSK-01** | LLM Context Window Overflow | Long conversations or large research findings exceed model token limits, causing Ollama errors. | Implement strict token budgeting: reserve 2,048 tokens for response, 1,024 for memory snapshot, 1,024 for conversation history, dynamically truncating oldest turns. |
| **RSK-02** | Voice Playback Desynchronization | Rapid sentence-chunked TTS produces overlapping or out-of-order audio chunks on the frontend. | Implement client-side sequential audio queueing with monotonic chunk sequence IDs (`chunk_index: 0, 1, 2...`). |
| **RSK-03** | Local Ollama Model Availability | Target machine lacks local GPU or does not have `qwen2.5:7b` / `llama3` pulled. | Include automated health-check on startup (`GET /api/tags`), informative error messages in UI, and optional cloud API key fallback. |
| **RSK-04** | Regression in S20/Sx1 Security Tests | Adding FastAPI endpoints or modifying request payloads breaks Sx1 red-team test suites. | Run full test suite (`pytest`) on every commit in S-NIM-01; no internal orchestrator contracts may be modified. |
