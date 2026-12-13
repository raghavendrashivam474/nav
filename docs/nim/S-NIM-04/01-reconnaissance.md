# S-NIM-04 — Phase 0: Repository Reconnaissance Report

**Programme:** NAV — Initial Manifestation  
**Sprint:** S-NIM-04 (Research Integration & Everyday Research Experience)  
**Baseline Commit:** `0f2d1d4` (tag `v-nim-03`)  
**Feature Branch:** `sprint/s-nim-04-research-integration`  
**Date:** March 2025  
**Author:** NAV Core Engineering  

---

## 1. Executive Summary

A comprehensive architectural and code reconnaissance was performed against release baseline `v-nim-03`.
NAV already possesses an advanced, mature research subsystem in `capabilities/research/` developed across S7–S10 and S15–S16. However, it is currently **unwired** in `runtime/application_container.py`, **absent** from the conversation routing lifecycle in `api/routes/conversation.py`, and has a verified **SSRF vulnerability** in its network retrieval boundary (`HttpxRetriever` in `capabilities/research/retrieval.py`).

By resolving the SSRF vulnerability with robust DNS resolution and private/loopback IP filter bounds, registering `ResearchCapability` into `ApplicationContainer`, adding research intent assessment into the conversational loop, and exposing progress and structured source citations via SSE, NAV can deliver an end-to-end evidence-grounded research experience without architectural duplication.

---

## 2. Baseline Status & Inventory

| Component / Subsystem | Location | Existing State | Assessment / Status |
| :--- | :--- | :--- | :--- |
| **Research Capability** | `capabilities/research/capability.py` | Implements `Capability` (`name="research"`) & `ResearchCapabilityInterface`. Supports session continuity, focus queries, memory persistence. | **Ready for Integration:** Needs container wiring and orchestrator registration. |
| **Research Service** | `capabilities/research/service.py` | Orchestrates discovery -> candidate tracking -> bounded concurrent retrieval -> evidence extraction -> synthesis. Emits `ProgressEvent`. | **Ready for Reuse:** Mature workflow engine. |
| **Retrieval Layer** | `capabilities/research/retrieval.py` | `HttpxRetriever` (HTML, text, PDF via `pypdf`, 10MB cap) and `MockRetriever`. | **Vulnerable:** Lacks SSRF validation (permits private IP ranges, cloud metadata, arbitrary ports, loopback). Must be secured. |
| **Search Providers** | `capabilities/research/providers/` | `DuckDuckGoSearchProvider` (`ddgs`), `BraveSearchProvider`, `SearchRouter`, `MockSearchProvider`. | **Ready for Reuse:** Pluggable and resilient to partial failures. |
| **Untrusted Content Defense** | `capabilities/research/security.py` | Encloses external text in `<untrusted_source_data>`, injects security directives, validates output against prompt injection patterns. | **Compliant with Sx1:** Strict separation of data vs instruction. |
| **Evidence & Provenance** | `capabilities/research/provenance.py`, `extraction.py`, `synthesis.py` | `ProvenanceTracker` issues deterministic source IDs; `EvidenceExtractor` and `EvidenceSynthesizer` use AIGateway or heuristics fallback. | **Production-Ready:** Provenance and citations are strictly preserved. |
| **Investigation Persistence** | `capabilities/research/investigation/` | SQLite repository (`nav_investigations.db`), models (`Investigation`, `Hypothesis`, `InvestigationActivity`). | **Available:** Can be wired for durable investigation sessions. |
| **Core Orchestration** | `core/orchestration/orchestrator.py` | S20 / Sx1.2 security checking on capability dispatch. Enforces trust levels and approval requirements. | **Active & Enforcing:** `ResearchCapability` will seamlessly integrate under S20 policy checks. |
| **Runtime Container** | `runtime/application_container.py` | Composition root. Currently only registers `CognitionCapability` in `CapabilityRegistry`. | **Integration Point:** Wire `ResearchCapability` and `InvestigationService` into container. |
| **Conversation Route** | `api/routes/conversation.py` | Handles POST `/{session_id}/messages` (sync and SSE stream). Calls `CognitionCapability` and `DefaultAIGateway`. | **Integration Point:** Add research intent detection & execution branch emitting progress events. |
| **Conversation Schemas** | `api/schemas/conversation.py` | `MessageRequest`, `MessageResponse`, `MessageListResponse`. | **Evolution Needed:** Add research metadata (sources, citations, investigation ID) to message contracts. |

---

## 3. Verified Security Gaps

### 3.1 SSRF Exposure in HTTP Retrieval (`HttpxRetriever`)
- **Inspection Finding**: `HttpxRetriever.retrieve()` in `capabilities/research/retrieval.py` passes the candidate URL directly to `httpx.Client(follow_redirects=True).stream("GET", source.url)`.
- **Risks**:
  1. Target hosts resolving to loopback (`127.0.0.1`, `::1`), private RFC1918 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), or cloud metadata services (`169.254.169.254`) are not blocked.
  2. DNS rebinding attacks can bypass naive URL string checks.
  3. Redirect chains can jump from a public domain to an internal IP.
  4. Non-standard ports (e.g. `http://internal-db:5432`) are not restricted.
- **Required Remediation**:
  - Implement a dedicated `SafeUrlValidator` or `SafeHttpxRetriever` checking:
    - Scheme: only `http` and `https`.
    - Hostname resolution: resolve all DNS A/AAAA records before request. Block all loopback, link-local, multicast, reserved, and RFC1918 private IPs.
    - Redirect safety: custom redirect hook/transport re-verifying resolved IP on every redirect hop.
    - Port restrictions: allow only standard web ports (80, 443, 8080, 8443) or configurable allowlist.
    - Hard timeouts and payload byte limits.

---

## 4. Test Baseline & Quality Verification

- **Baseline Tests:** `pytest tests/` executed cleanly: **1165 passed**, 1 skipped, 2 deselected.
- **Existing Research Suite:** `pytest tests/test_research.py` executed cleanly: **19 passed** in 1.26s.
- **Mypy Static Typing:** Clean across 51 core source files.
- **Ruff Linting:** 1 minor fixable import sorting issue in `runtime/application_container.py`.

---

## 5. Integration Architecture Recommendation

1. **Intent Classification**:
   - In `CognitionCapability` or via an `IntentEvaluator`, detect whether an incoming user prompt requires direct answer vs. research investigation.
   - Classification triggers: explicit research commands (`"research ..."`, `"investigate ..."`, `"compare ..."`, `"find sources for ..."`) or queries requiring external/recent technical verification.
2. **Execution Flow**:
   - Direct: Follow existing direct cognition flow via `ai_gateway`.
   - Research: Route through `Orchestrator` to `ResearchCapability` (with S20 security enforcement).
   - In SSE mode: Emit intermediate research progress events (`stage: DISCOVERY`, `stage: RETRIEVAL`, `stage: SYNTHESIS`) before final token stream or formatted response.
3. **Evidence & Provenance Delivery**:
   - Format research responses with clear executive answer, supported findings, and structured source citations (`[1] Title - URL`).
   - Deliver structured sources in the message metadata / SSE payload for UI card rendering.
4. **Continuity & Durability**:
   - Link research sessions to the active conversation session in `SQLiteLedgerRepository`.
   - Allow user to refer back to previous research findings within the conversation without loss of context.
