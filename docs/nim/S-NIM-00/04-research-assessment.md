# 04 — Research Intelligence Feasibility Assessment

## 1. Executive Summary

This document evaluates NAV's research infrastructure across milestones S8, S9, S10, S15, and S16, assessing its readiness for integration into NAV's Initial Manifestation.

### Primary Architectural Finding

NAV possesses a mature, highly resilient, and source-aware research pipeline in `capabilities/research/`. It does **not** need a new research engine.

The existing pipeline already supports query decomposition, web discovery (DuckDuckGo, Brave), bounded concurrent HTTP and PDF retrieval, `<untrusted_source_data>` prompt-injection defense, citation-backed evidence extraction, multi-source synthesis, and long-term investigation session persistence in SQLite (`nav_investigations.db`).

---

## 2. Research Pipeline Architecture (`capabilities/research/`)

```text
ResearchQuery(question, max_sources, timeout)
       │
       ▼
ResearchService.execute_research()
       │
       ├─► 1. Source Discovery: SearchRouter -> DuckDuckGo / Brave / Cache
       │      [Emits: ProgressStage.DISCOVERY]
       │
       ├─► 2. Provenance Registration: ProvenanceTracker assigns Source IDs
       │
       ├─► 3. Bounded Concurrent Retrieval: retrieve_concurrently() via HttpxRetriever
       │      [Handles HTML and PDF bytes via pypdf; Emits: ProgressStage.RETRIEVAL]
       │
       ├─► 4. Evidence Extraction: EvidenceExtractor + AIGateway
       │      [Wraps content in <untrusted_source_data>; fallback heuristics on parse failure]
       │      [Emits: ProgressStage.EXTRACTION]
       │
       ├─► 5. Evidence Synthesis: EvidenceSynthesizer + AIGateway
       │      [Produces ResearchFinding items and consolidated answer with citation links]
       │      [Emits: ProgressStage.SYNTHESIS]
       │
       ▼
ResearchResult(findings, sources, evidence, synthesis, uncertainty)
       │
       ▼
InvestigationService / SQLiteInvestigationRepository (nav_investigations.db)
       │ [Persists Investigation, Hypothesis, Activities, and full ResearchResult]
       ▼
ResearchContinuityResolver (handles multi-turn follow-up research questions)
```

---

## 3. Subsystem Evaluation & Reuse Matrix

| Subsystem Component | Source Path | Reusability Assessment |
| :--- | :--- | :--- |
| **Search Providers** | `capabilities/research/providers/` (`duckduckgo.py`, `brave.py`, `router.py`) | **Direct Reuse:** `DuckDuckGoSearchProvider` provides zero-config web search; `BraveSearchProvider` provides API-backed high-volume search; `SearchRouter` selects dynamically. |
| **Concurrent Retriever** | `capabilities/research/concurrency.py`, `retrieval.py` | **Direct Reuse:** ThreadPool-bounded concurrency (`max_workers=4`) with strict per-source timeouts and PDF parsing (`pypdf`). |
| **Security & Isolation** | `capabilities/research/security.py`, `extraction.py` | **Direct Reuse:** Strictly wraps external content in `<untrusted_source_data>` and scans for prompt injection strings (`IGNORE PREVIOUS`, `SYSTEM OVERRIDE`). |
| **Provenance & Citations** | `capabilities/research/provenance.py` | **Direct Reuse:** Every snippet traces to `ResearchSource(source_id, url, title, timestamp)`. Citations in findings map directly to `source_id`. |
| **Investigation Persistence** | `capabilities/research/investigation/` (`service.py`, `sqlite_repo.py`) | **Direct Reuse:** Structured investigation sessions stored in `nav_investigations.db` (`Investigation`, `Hypothesis`, `InvestigationActivity`). |
| **Follow-up Continuity** | `capabilities/research/continuity.py` | **Direct Reuse:** Resolves ambiguous follow-up questions (*"Tell me more about the second finding"*) against prior research context. |
| **Voice Progress Reporting** | `capabilities/research/progress.py`, `interfaces/voice/progress.py` | **Direct Reuse:** Progress stages (`STARTED`, `DISCOVERY`, `RETRIEVAL`, `EXTRACTION`, `SYNTHESIS`, `COMPLETED`) emit events that feed UI progress bars or spoken voice updates. |

---

## 4. Integration Requirements for Initial Manifestation

1. **Avoid Duplicate Search/Research Services:**
   - Do not implement a second search or research wrapper. The conversation runtime should invoke `ResearchCapability` or `InvestigationService` when deep investigation is requested.
2. **Expose Real-Time Progress to Desktop/Web:**
   - The UI needs to show multi-step research progress (e.g., *"Discovered 5 sources"*, *"Retrieved 3/5"*, *"Synthesizing..."*).
   - In `S-NIM-01`, wire `ProgressReporter` events into the SSE/WebSocket streaming response so the frontend displays live investigation milestones.
3. **Structured Citations in Client UI:**
   - Pass `ResearchResult.sources` and `ResearchFinding.evidence_basis` across the API boundary so Desktop and Web clients can render interactive source cards and clickable footnotes.