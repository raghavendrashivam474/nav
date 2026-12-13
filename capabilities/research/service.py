"""Research Service - S7 + S8 + S9 + S10 + S-NIM-04.

S10 additions:
  - Optional search result caching (discovery-level, not synthesis-level)
  - Cache preserves provenance integrity

S-NIM-04 additions:
  - Per-execution ProgressReporter override for real-time SSE progress streaming.
"""

from __future__ import annotations

import os
from typing import Any

from capabilities.research.cache import ResearchCache
from capabilities.research.concurrency import (
    DEFAULT_MAX_WORKERS,
    RetrievalOutcome,
    retrieve_concurrently,
)
from capabilities.research.discovery import MockSearchProvider
from capabilities.research.extraction import EvidenceExtractor
from capabilities.research.progress import (
    NullProgressReporter,
    ProgressEvent,
    ProgressReporter,
    ProgressStage,
)
from capabilities.research.provenance import ProvenanceTracker
from capabilities.research.retrieval import MockRetriever
from capabilities.research.synthesis import EvidenceSynthesizer
from core.contracts.ai import AIGateway
from core.contracts.research import (
    ResearchEvidence,
    ResearchQuery,
    ResearchResult,
    RetrievedContent,
    SearchProvider,
    SourceRetriever,
    SourceStatus,
)
from core.log import get_logger

logger = get_logger(__name__)


class ResearchService:
    """Core workflow engine for systematic investigation."""

    def __init__(
        self,
        gateway: AIGateway | None = None,
        search_provider: SearchProvider | None = None,
        retriever: SourceRetriever | None = None,
        progress_reporter: ProgressReporter | None = None,
        max_concurrent_retrievals: int = DEFAULT_MAX_WORKERS,
        cache: ResearchCache | None = None,
    ) -> None:
        self.search_provider = search_provider or self._default_search_provider()
        self.retriever = retriever or MockRetriever()
        self.gateway = gateway
        self.progress_reporter = progress_reporter or NullProgressReporter()
        self.max_concurrent_retrievals = max(1, max_concurrent_retrievals)
        self.cache = cache
        self.extractor: EvidenceExtractor | None = None
        self.synthesizer: EvidenceSynthesizer | None = None
        if gateway is not None:
            self.extractor = EvidenceExtractor(gateway)
            self.synthesizer = EvidenceSynthesizer(gateway)

    @staticmethod
    def _default_search_provider() -> SearchProvider:
        provider_name = os.environ.get("NAV_SEARCH_PROVIDER", "mock").lower().strip()
        if provider_name == "duckduckgo":
            from capabilities.research.providers.duckduckgo import (
                DuckDuckGoSearchProvider,
            )

            logger.info("Using live search provider: duckduckgo")
            return DuckDuckGoSearchProvider()
        if provider_name == "brave":
            from capabilities.research.providers.brave import (
                BraveSearchProvider,
            )

            logger.info("Using live search provider: brave")
            return BraveSearchProvider()
        if provider_name != "mock":
            logger.warning(
                "Unknown NAV_SEARCH_PROVIDER='%s', falling back to mock",
                provider_name,
            )
        return MockSearchProvider()

    def _emit(
        self,
        reporter: ProgressReporter | Any,
        stage: ProgressStage,
        message: str,
        completed: int = 0,
        total: int = 0,
        **metadata: object,
    ) -> None:
        try:
            event = ProgressEvent(
                stage=stage,
                message=message,
                completed=completed,
                total=total,
                metadata={k: v for k, v in metadata.items()},
            )
            if hasattr(reporter, "report"):
                reporter.report(event)
            elif callable(reporter):
                reporter(event)
        except Exception as exc:
            logger.warning("Progress reporting failed (non-fatal): %s", exc)

    def execute_research(
        self,
        query: ResearchQuery,
        progress_reporter: ProgressReporter | None = None,
    ) -> ResearchResult:
        reporter = progress_reporter or self.progress_reporter
        logger.info("Starting research on query: '%s'", query.question)
        self._emit(reporter, ProgressStage.STARTED, f"Research started: {query.question}")
        tracker = ProvenanceTracker(query)

        # 1. Source Discovery (with optional cache)
        candidates = None
        cache_hit = False
        if self.cache is not None and query.max_sources > 0:
            candidates = self.cache.get(query)
            if candidates is not None:
                cache_hit = True
                logger.info("Cache hit for discovery: %d candidates", len(candidates))

        if candidates is None:
            try:
                candidates = self.search_provider.discover(query)
                logger.info("Discovered %d candidate source(s)", len(candidates))
            except Exception as exc:
                logger.error("Search discovery failed: %s", exc)
                candidates = []

            if self.cache is not None and candidates:
                self.cache.put(query, candidates)

        self._emit(
            reporter,
            ProgressStage.DISCOVERY,
            f"Discovered {len(candidates)} source(s)" + (" (cached)" if cache_hit else ""),
            completed=len(candidates),
            total=len(candidates),
        )

        # 2. Registration & Deduplication
        for candidate in candidates[: query.max_sources]:
            tracker.register_candidate(candidate)

        registered_sources = tracker.get_sources()

        # 3. Bounded Concurrent Retrieval (S8)
        self._emit(
            reporter,
            ProgressStage.RETRIEVAL,
            f"Retrieving {len(registered_sources)} source(s)",
            completed=0,
            total=len(registered_sources),
        )

        def _on_source_complete(completed: int, total: int, url: str) -> None:
            self._emit(
                reporter,
                ProgressStage.RETRIEVAL,
                f"Retrieved {completed}/{total} sources",
                completed=completed,
                total=total,
                source_url=url,
            )

        outcomes: list[RetrievalOutcome] = retrieve_concurrently(
            retriever=self.retriever,
            sources=registered_sources,
            max_chars=query.max_content_chars,
            timeout=query.timeout_seconds,
            max_workers=self.max_concurrent_retrievals,
            on_source_complete=_on_source_complete,
        )

        retrieved_contents: list[RetrievedContent] = []
        for outcome in outcomes:
            if outcome.success and outcome.content is not None:
                tracker.update_status(outcome.source.source_id, SourceStatus.RETRIEVED)
                retrieved_contents.append(outcome.content)
            else:
                tracker.update_status(
                    outcome.source.source_id,
                    SourceStatus.FAILED,
                    error=outcome.error,
                )

        # 4. AI-assisted Evidence Extraction
        self._emit(
            reporter,
            ProgressStage.EXTRACTION,
            f"Extracting evidence from {len(retrieved_contents)} source(s)",
            completed=0,
            total=len(retrieved_contents),
        )

        all_evidence: list[ResearchEvidence] = []
        for idx, content in enumerate(retrieved_contents, 1):
            if self.extractor is not None:
                extracted = self.extractor.extract(query, content)
            else:
                extracted = EvidenceExtractor._fallback_extraction(
                    content.source_id, content.text, query.question
                )
            all_evidence.extend(extracted)
            self._emit(
                reporter,
                ProgressStage.EXTRACTION,
                f"Extracted evidence from {idx}/{len(retrieved_contents)}",
                completed=idx,
                total=len(retrieved_contents),
            )

        logger.info("Total extracted evidence points: %d", len(all_evidence))

        # 5. AI-assisted Synthesis
        self._emit(reporter, ProgressStage.SYNTHESIS, "Synthesizing findings")
        final_sources = tracker.get_sources()
        evidence_tuple = tuple(all_evidence)

        if self.synthesizer is not None:
            result = self.synthesizer.synthesize(
                query=query,
                sources=final_sources,
                evidence=evidence_tuple,
            )
        else:
            result = EvidenceSynthesizer._fallback_synthesis(
                query=query,
                sources=final_sources,
                evidence=evidence_tuple,
            )

        self._emit(
            reporter,
            ProgressStage.COMPLETED,
            "Research complete",
            completed=1,
            total=1,
            sources_retrieved=len(retrieved_contents),
            sources_failed=len(final_sources) - len(retrieved_contents),
            evidence_count=len(all_evidence),
        )

        return result
