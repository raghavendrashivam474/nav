# 0031. Secure Research Runtime Integration

Date: 2025-03
Status: Accepted

## Context
NAV requires an everyday, evidence-grounded research capability accessible through its unified conversational runtime. Earlier development established a research subsystem (`capabilities/research/`), but it remained disconnected from the headless runtime composition root (`runtime/application_container.py`), lacked conversational intent classification in `api/routes/conversation.py`, and contained an unmitigated SSRF vulnerability in `capabilities/research/retrieval.py` when retrieving external HTTP resources.

## Decisions

1. **SSRF Hardening & Safe HTTP Retrieval Boundary**:
   - Introduce a hardened network fetcher (`SafeHttpxRetriever` / `SafeUrlValidator`) in `capabilities/research/retrieval.py`.
   - Validate URL schemes (strictly `http` and `https`), resolve all DNS A/AAAA records before connection, and prohibit loopback (`127.0.0.0/8`, `::1`), private RFC1918 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`, `fe80::/10`), multicast (`224.0.0.0/4`, `ff00::/8`), and cloud metadata IP endpoints (`169.254.169.254`).
   - Implement custom redirect handling that re-resolves and re-validates the IP address at every redirect hop to prevent DNS rebinding and cross-boundary redirects.
   - Enforce standard web ports (80, 443, 8080, 8443) and bounded payload download caps (10 MB).

2. **Container Composition & S20 Security Integration**:
   - Instantiate `ResearchCapability` within `runtime/application_container.py` reusing existing `AIGateway`, `MemoryService`, and `SQLiteContextStore`.
   - Register `ResearchCapability` with `CapabilityRegistry` under name `"research"`.
   - Retain `Orchestrator` S20 policy checks: `research.*` actions are evaluated by `SecurityService` ensuring actor trust level and permission boundaries are preserved.

3. **Conversational Intent Assessment & Progress Streaming**:
   - In `api/routes/conversation.py`, assess if a user utterance requests investigation (`"research ..."`, `"investigate ..."`, `"compare ..."`, `"find sources ..."`).
   - For research requests, invoke the research pipeline, emit real-time SSE progress events (`stage: STARTED`, `DISCOVERY`, `RETRIEVAL`, `EXTRACTION`, `SYNTHESIS`), format the response with executive findings and structured source citations, and persist the complete turn in `SQLiteLedgerRepository`.

4. **Data Isolation & Memory Boundaries**:
   - External web text remains strictly isolated within `<untrusted_source_data>` tags and is never interpreted as executable authority.
   - Research evidence and findings are not automatically dumped into personal memory; memory persistence is explicit and governed by existing memory service contracts.

## Consequences

- NAV conversational runtime gains end-to-end research capabilities with zero architectural duplication.
- Server-Side Request Forgery is deterministically blocked at the network transport level.
- Multi-device clients (Desktop Tauri/React and Android) consume research results and live progress through the existing SSE `/messages` endpoint.
