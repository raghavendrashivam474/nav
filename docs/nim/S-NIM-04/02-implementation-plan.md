# S-NIM-04 — Phase 1: Implementation Plan

**Sprint:** S-NIM-04 (Research Integration & Everyday Research Experience)  
**Status:** Approved  

---

## 1. Work Breakdown Structure

### Stage 1: Security Hardening (SSRF Protection & Untrusted Content)
1. Implement `SafeUrlValidator` in `capabilities/research/retrieval.py` and `security.py`:
   - Enforce strict scheme validation (`http`, `https`).
   - Implement pre-request DNS resolution for all A and AAAA records.
   - Enforce IP blocklists: loopback, RFC1918 private, link-local, multicast, IPv6-mapped IPv4, cloud metadata (`169.254.169.254`).
   - Implement redirect re-validation hook verifying each redirect destination.
   - Enforce port allowlist (80, 443, 8080, 8443) and payload byte streaming limits (10 MB).
2. Write comprehensive unit & security tests in `tests/test_research_security.py` verifying SSRF protections against loopback, private ranges, redirects, and bad schemes.

### Stage 2: Research Intent Assessment & Formatting
1. Create `ResearchIntentClassifier` / helper in `capabilities/research/intent.py` (or integrated into `CognitionCapability` / `api/routes/conversation.py`):
   - Deterministically identify explicit research queries (`"research ..."`, `"investigate ..."`, `"compare ..."`, `"find sources for ..."`).
   - Distinguish direct conversational questions from queries requiring external web discovery.
2. Implement structured research response synthesis formatting:
   - Executive answer summarizing key findings.
   - Bulleted findings with confidence and notes.
   - Formatted source citations (`[1] Title — URL`).

### Stage 3: Runtime Container & Orchestrator Wiring
1. In `runtime/application_container.py`:
   - Instantiate `ResearchCapability` with `DefaultAIGateway`, `MemoryService`, and `HttpxRetriever` (with SSRF protection).
   - Register `ResearchCapability` in `CapabilityRegistry`.
   - Expose `research_capability` property on `ApplicationContainer`.

### Stage 4: Conversation Route & Streaming Progress Integration
1. In `api/routes/conversation.py`:
   - Check research intent on inbound user message.
   - If research is triggered:
     - In SSE streaming mode: Attach an in-memory `ProgressReporter` callback that yields `event: progress` with stage, message, and completion counters.
     - Execute research through `ResearchCapability` / `Orchestrator`.
     - Stream synthesized markdown response tokens or emit formatted response.
     - Persist the complete research response turn in `SQLiteLedgerRepository`.
   - In synchronous mode: execute research and return `MessageResponse` with full content.
2. In `api/routes/voice.py`:
   - Ensure voice turns requesting research execute research and synthesize speech from the executive answer without blocking.

### Stage 5: Desktop Client UI Integration & Verification
1. In `ui/src/services/api.ts` & `ui/src/components/ChatArea.tsx`:
   - Update SSE event consumer to handle `event: progress` displaying a real-time research progress pill / status indicator during active investigations.
   - Verify citation rendering in message cards.

### Stage 6: Quality Gates & Documentation
1. Run full test suite (`pytest tests/`), verify 100% pass.
2. Run `ruff` and `mypy` checks.
3. Generate completion reports and tag `v-nim-04`.
