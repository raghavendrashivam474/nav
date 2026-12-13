# Post-Completion Engineering Report: S-NIM-04 — Research Integration & Everyday Research Experience

**To:** Principal / Senior Systems & Architecture Review  
**From:** NAV Core Runtime & Full-Stack Engineering  
**Sprint:** S-NIM-04 — Research Integration & Everyday Research Experience  
**Baseline Tag:** `v-nim-03` (`0f2d1d4`)  
**Target Release Tag:** `v-nim-04`  
**Feature Branch:** `sprint/s-nim-04-research-integration`  
**Status:** Implementation Complete, 1,178/1,178 Regression Tests Passing, UI Build Verified  

---

## 1. Executive Summary

Sprint **S-NIM-04** elevated NAV's research engine (`capabilities/research/`, originally built across S7–S10 and S15–S16) from an isolated library into a first-class, security-hardened runtime capability integrated across text conversation, Server-Sent Event (SSE) streaming, Desktop UI, Android client contracts, and push-to-talk voice interaction.

Rather than introducing a duplicate research pipeline or parallel orchestration path, S-NIM-04 wired the existing `ResearchService` and `ResearchCapability` into `ApplicationContainer` and `CapabilityRegistry`, closed the open **Server-Side Request Forgery (SSRF)** vulnerability identified in S-NIM-00 (`08-security-assessment.md`, Threat 4), preserved S8's untrusted external content boundaries (`<untrusted_source_data>`, Threat 3), and built a deterministic conversational intent router that invokes external research only when warranted.

---

## 2. What Was Implemented & How

### 2.1 Multi-Layered SSRF Protection (`capabilities/research/retrieval.py`)
**Objective:** Close S-NIM-00 Threat 4 (unrestricted URL fetching and blind redirect following in `HttpxRetriever`).

**How It Was Implemented:**
1. **`SSRFBlockedError(PermissionError)`**: Dedicated exception class signaling policy violations before or during network I/O.
2. **`_is_ip_prohibited(ip_str)`**:
   - Strips IPv6 zone indices (`%eth0`) and brackets.
   - Parses IPv4 and IPv6 literals via Python's `ipaddress.ip_address`.
   - Unwraps IPv4-mapped IPv6 addresses (`addr.ipv4_mapped`, e.g., `::ffff:127.0.0.1` $\rightarrow$ `127.0.0.1`) so IPv4 rules cannot be bypassed via IPv6 notation.
   - Evaluates strict network prohibitions in order:
     - `addr.is_loopback` (`127.0.0.0/8`, `::1`)
     - `addr.is_link_local` (`169.254.0.0/16`, AWS/GCP/Azure metadata `169.254.169.254`, `fe80::/10`)
     - `addr.is_private` (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `fc00::/7`)
     - `addr.is_multicast`, `addr.is_reserved`, `addr.is_unspecified` (`0.0.0.0`)
     - Shared Carrier-Grade NAT (`100.64.0.0/10`)
3. **`SafeUrlValidator`**:
   - **Scheme Allowlist**: Enforces `ALLOWED_SCHEMES = {"http", "https"}`. Blocks `file://`, `ftp://`, `gopher://`, `data://`, `javascript://`.
   - **Credential Stripping**: Rejects any URL containing embedded `username` or `password` (`user:pass@host`).
   - **Hostname Blocklist**: Rejects `localhost`, `localhost.localdomain`, `metadata.google.internal`, `metadata`, `.internal`, and `.local` suffixes.
   - **Port Allowlist**: Enforces `ALLOWED_PORTS = {80, 443, 8080, 8443}` to prevent internal service port-scanning (e.g., Redis `6379`, Postgres `5432`, local admin ports).
   - **Pre-Connection DNS Resolution**: Resolves the hostname via `socket.getaddrinfo(..., proto=socket.IPPROTO_TCP)` (or an injected deterministic resolver for unit tests) and validates **every** returned A/AAAA record against `_is_ip_prohibited()`. If even one record resolves to a prohibited range, the request is aborted before a socket is opened.
4. **Per-Hop Redirect Validation in `HttpxRetriever.retrieve()`**:
   - Disabled `follow_redirects=True` on `httpx.Client` (`follow_redirects=False`).
   - Implemented an explicit redirect loop bounded by `DEFAULT_MAX_REDIRECTS = 5`.
   - On any `3xx` redirect response, extracts the `Location` header, resolves relative paths via `urllib.parse.urljoin()`, and runs `self.validator.validate(next_url)` before following the hop. This defeats open-redirect SSRF chains (`https://public-site.example/redirect?url=http://169.254.169.254/latest/meta-data/`).

---

### 2.2 Conversational Research Intent & Markdown Provenance Formatting (`capabilities/research/intent.py`)
**Objective:** Ensure NAV invokes external research when a user asks an investigative question or issues an explicit research request (R-04), asks for clarification when a research command is underspecified, and answers everyday conversational turns directly via the Model Gateway without unnecessary research latency (R-05).

**How It Was Implemented:**
1. **`ResearchIntentAssessment` (Frozen Dataclass)**:
   - Fields: `should_research: bool`, `needs_clarification: bool`, `query: str`, `clarification_prompt: str | None`, `reason: str`, `confidence: float`.
2. **`assess_research_intent(text)`**:
   - **Stage 1 — Conversational Fast-Path Bypass**: Matches greetings, gratitude, identity checks, and short conversational phrases (`_CONVERSATIONAL_BYPASS_PATTERNS`). Immediately returns `should_research=False`.
   - **Stage 2 — Underspecified Command Detection**: Detects bare commands like `"research"`, `"search for"`, `"look up"` where the remaining subject has $<3$ characters or belongs to vague pronouns (`"something"`, `"anything"`, `"it"`, `"this"`). Returns `needs_clarification=True` with a helpful clarification prompt.
   - **Stage 3 — Explicit Prefix Extraction**: Strips prefixes such as `"please research ..."`, `"investigate ..."`, `"do a deep dive on ..."` and extracts the clean core query with `confidence=0.95`.
   - **Stage 4 — Investigative Pattern Matching**: Detects natural-language questions requiring external synthesis (`"what are the latest..."`, `"compare X and Y"`, `"pros and cons of..."`, `"current state of..."`, `"peer-reviewed..."`, `"cite sources..."`) with `confidence=0.80`.
3. **`format_research_findings_as_markdown(result)`**:
   - Transforms a `ResearchResult` into a structured, human-readable Markdown report preserving S7/S8 provenance:
     - Executive lead statement
     - **Key Findings** (with `[Supported]` badges and notes)
     - **Conflicting Evidence** (when sources disagree)
     - **Uncertainties & Limitations** (explicit epistemic humility)
     - **Open Questions**
     - **Sources** (numbered bibliography with title, publisher, and canonical URL; failed sources marked `(retrieval failed)`).

---

### 2.3 Runtime Container & Capability Registry Wiring (`runtime/application_container.py`, `core/capabilities/registry.py`)
**Objective:** Integrate research through the single shared runtime container without bypassing `Orchestrator` or `SecurityService` (R-02, R-03, R-08).

**How It Was Implemented:**
1. **`CapabilityRegistry.has(capability_name)`**: Added a non-throwing boolean lookup method on `CapabilityRegistry` so routes can safely check capability availability.
2. **`ApplicationContainer` Initialization**:
   - Instantiates `ResearchSessionStore()`, `ResearchService(gateway=self.ai_gateway)`, and `ResearchCapability(service=self.research_service, session_store=self.research_session_store)`.
   - Registers `self.research_capability` with `self._capability_registry` alongside `cognition` and `memory`.
   - When `init_ai=True` upgrades the container's `AIGateway` to the live `GatewayRouter`, re-binds `EvidenceExtractor(self.ai_gateway)` and `EvidenceSynthesizer(self.ai_gateway)` on `self.research_service` so extraction and synthesis route through NAV's configured local/cloud model policies.

---

### 2.4 Real-Time Progress Bridging & Conversational SSE Streaming (`capabilities/research/service.py`, `capabilities/research/capability.py`, `api/routes/conversation.py`)
**Objective:** Stream live multi-stage research progress (`started`, `discovery`, `retrieval`, `extraction`, `synthesis`, `completed`) over the existing `/api/v1/sessions/{session_id}/messages` SSE endpoint without breaking standard token streaming (R-12, R-13).

**How It Was Implemented:**
1. **Per-Request `ProgressReporter` Override**:
   - Extended `ResearchService.execute_research(query, progress_reporter=...)` and `ResearchCapability.execute(request)` to accept a per-invocation `progress_reporter` in `request.payload["progress_reporter"]`.
2. **Thread-Safe Async Queue Bridge (`_QueueProgressReporter`)**:
   - Because `ResearchService.execute_research()` runs synchronous thread-pool retrieval and extraction via `asyncio.to_thread(...)` while FastAPI's `StreamingResponse` consumes an async generator on the event loop, `_QueueProgressReporter` bridges threads using `loop.call_soon_threadsafe(queue.put_nowait, ("progress", payload))`.
3. **Unified SSE Event Sequence**:
   - Emits `event: start` (`{"session_id": ...}`).
   - As the background thread progresses through discovery, concurrent retrieval, evidence extraction, and synthesis, yields `event: progress` (`{"stage": "...", "message": "...", "completed": n, "total": m}`).
   - Once synthesis finishes, chunks the formatted Markdown report and emits `event: token` events followed by `event: done` (`{"content": full_reply, "research": true}`).
   - Persists the final assistant turn in `ConversationLedger` with metadata `{"mode": "research", ...}` associated with the active `session_id` and `device_id`.

---

### 2.5 Voice Route Integration (`api/routes/voice.py`)
**Objective:** Preserve full voice compatibility and allow spoken research questions to route through the research capability (R-15).

**How It Was Implemented:**
- In `POST /api/v1/voice/interact`, after STT transcription and user turn persistence, runs `assess_research_intent(transcript)`.
- If `intent.should_research` is `True`, routes the query through `container.orchestrator.route_request("research", ...)` (or returns the clarification prompt if `needs_clarification` is `True`), formats the findings, persists the assistant turn in the session ledger, and passes the response to the TTS provider for audio synthesis.

---

### 2.6 Desktop UI Progress Consumption & Android Verification (`ui/src/services/api.ts`, `ui/src/App.tsx`)
**Objective:** Surface real-time research progress on Desktop (R-13) and verify Android compatibility (R-14).

**How It Was Implemented:**
- Extended `streamMessage()` in `ui/src/services/api.ts` with an optional `onProgress?: (progress: string) => void` callback triggered on `eventType === 'progress'`.
- Updated `handleSendMessage()` in `ui/src/App.tsx` to display `[Researching: <stage message>]` in the streaming indicator while research stages execute prior to token arrival.
- Verified that `android/app/src/main/java/com/nav/android/data/NavApiClient.kt` uses a `when` block over `eventType` (`"token"`, `"done"`, `"error"`), safely ignoring `"progress"` events without throwing exceptions and capturing the full research report on `"done"`.

---

## 3. Problems Encountered & How We Mitigated Them

During implementation and integration testing, we encountered **six specific technical problems**. Below is the root cause and exact mitigation for each:

### Problem 1: IPv4 Link-Local (`169.254.169.254`) Masked by `addr.is_private`
- **Symptom:** `test_blocks_cloud_metadata_ip` in `tests/test_research_security.py` failed because the error message reported `"Private network address prohibited: 169.254.169.254"` instead of `"Link-local / cloud metadata address prohibited"`.
- **Root Cause:** In Python's standard library `ipaddress.IPv4Address`, `169.254.0.0/16` returns `True` for **both** `.is_private` and `.is_link_local`. Because `if addr.is_private:` was evaluated before `if addr.is_link_local:`, link-local addresses were classified generically as private networks.
- **Mitigation:** Reordered the checks in `_is_ip_prohibited()` in `capabilities/research/retrieval.py` so `addr.is_loopback` and `addr.is_link_local` are evaluated before `addr.is_private`.

### Problem 2: `Orchestrator.route_request()` Failed with `TypeError: cannot pickle '_asyncio.Future' object`
- **Symptom:** When streaming a research turn over SSE, passing `_QueueProgressReporter` (which holds references to an `asyncio.Queue` and event loop) inside `CapabilityRequest.payload["progress_reporter"]` caused `Orchestrator.route_request()` to crash before reaching `ResearchCapability`.
- **Root Cause:** `Orchestrator.route_request()` called `copy.deepcopy(request.payload)` to isolate request payloads. `copy.deepcopy` attempts to pickle internal C/asyncio objects (`_asyncio.Future` / `uvloop` / `proactor` handles) inside `asyncio.Queue`, raising `TypeError`.
- **Mitigation:** Updated payload copying in `core/orchestration/orchestrator.py` to copy dictionary keys individually, falling back to shallow reference assignment (`copied_payload[k] = v`) for runtime callback/reporter objects that cannot be deep-copied.

### Problem 3: `CapabilityRegistry` Lacked a `.has()` Lookup Method
- **Symptom:** Calling `container.orchestrator.registry.has("research")` in `api/routes/conversation.py` raised `AttributeError: 'CapabilityRegistry' object has no attribute 'has'`.
- **Root Cause:** `CapabilityRegistry` in `core/capabilities/registry.py` only exposed `register()`, `get()` (which raises `CapabilityNotFoundError`), and `list_capabilities()`.
- **Mitigation:** Added `def has(self, capability_name: str) -> bool: return capability_name in self._capabilities` to `CapabilityRegistry`.

### Problem 4: Unmocked Retriever Attempted Live DNS & Network Calls in API Tests
- **Symptom:** `test_research_sync_turn` and `test_voice_interact_routes_research_question` in `tests/api/test_conversation_research.py` failed with DNS resolution errors (`socket.gaierror: [Errno 11001] getaddrinfo failed`) when `MockSearchProvider` generated synthetic URLs (e.g., `https://nature.example.com/...`) and `HttpxRetriever`'s `SafeUrlValidator` attempted live OS DNS resolution.
- **Root Cause:** `ApplicationContainer(init_ai=False)` initialized `ResearchService` with the default retriever unless explicitly overridden with `MockRetriever` in the test fixture.
- **Mitigation:** Configured `MockRetriever` in the `test_container` fixture in `tests/api/test_conversation_research.py` and gave `MockRetriever` an internal `SafeUrlValidator` with a deterministic synthetic DNS resolver (`resolver=lambda host, port: ["93.184.216.34"]`) so SSRF structural/IP literal checks still run offline without external DNS dependencies.

### Problem 5: `MockResearchGateway` Prompt Signature Mismatch in Integration Tests
- **Symptom:** In `tests/api/test_conversation_research.py`, `EvidenceExtractor` and `EvidenceSynthesizer` fell back to heuristic uncertainty formatting (`**Uncertainties & Limitations:**`) instead of producing `**Key Findings:**`.
- **Root Cause:** `MockResearchGateway.generate()` initially inspected `role == "system"` messages for legacy prompt strings, whereas `EvidenceExtractor` and `EvidenceSynthesizer` construct `role == "user"` prompts via `build_safe_extraction_prompt()` and `build_safe_synthesis_prompt()` with `options={"routing": {"task_type": "research_extraction" | "research_synthesis"}}`.
- **Mitigation:** Updated `MockResearchGateway.generate()` in `tests/api/test_conversation_research.py` to match `task_type` and the exact JSON schemas expected by `EvidenceExtractor._parse_response()` and `EvidenceSynthesizer._parse_synthesis()`.

### Problem 6: `MagicMock` Truthiness on `response.is_redirect` in Legacy PDF Unit Test
- **Symptom:** Running the full 1,178-test regression suite revealed a failure in `tests/test_s9_pdf_retrieval.py::TestHttpxRetrieverPdfRouting::test_httpx_retriever_dispatches_pdf` (`ValueError: Redirect response missing Location header`).
- **Root Cause:** The S9 unit test mocked `httpx.Client.stream` using an untyped `unittest.mock.MagicMock()` without setting `mock_response.is_redirect = False`. In Python, accessing an unset attribute on `MagicMock` returns a new `MagicMock` instance, which is truthy (`bool(mock_response.is_redirect) == True`), causing `if response.is_redirect:` to enter the redirect branch.
- **Mitigation:** Hardened the redirect condition in `capabilities/research/retrieval.py` to:
  ```python
  if getattr(response, "is_redirect", False) is True or (
      isinstance(getattr(response, "status_code", None), int)
      and 300 <= response.status_code < 400
  ):
  ```
  This guarantees `is_redirect` only triggers on an actual boolean `True` or an integer `3xx` HTTP status code, preserving full compatibility with both real `httpx.Response` objects and `MagicMock` test doubles.

---

## 4. Verification Summary

| Test / Build Target | Command | Result |
| :--- | :--- | :--- |
| **SSRF & Research Security Suite** | `pytest tests/test_research_security.py` | **8 passed** |
| **Core Research Engine Suite** | `pytest tests/test_research.py` | **19 passed** |
| **Conversational & Voice Research API** | `pytest tests/api/test_conversation_research.py` | **5 passed** |
| **Full Repository Regression Suite** | `pytest -q` | **1,178 passed, 1 skipped, 0 failures** |
| **Desktop Frontend TypeScript & Vite Build** | `npm --prefix ui run build` | **Succeeded (`dist/` built cleanly)** |

---

### Ready for Final Git Commit, Merge, and Tag (`v-nim-04`)
Shall we write this engineering report to `docs/nim/S-NIM-04/07-post-completion-engineering-report.md` and execute the final git commit, merge to `main`, and tag `v-nim-04`?