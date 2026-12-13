"""Memory -> Context integration — S14 + S-NIM-05.

Provides the bridge that allows NAV's Memory Intelligence (S13) and
Research Capabilities (S-NIM-04) to inform its Context Foundation (S12)
without merging the systems or duplicating storage.

Key principles:
    - Memory informs Context; Memory does not become Context.
    - Research provides external evidence; it is not durable personal memory.
    - Context composition is strictly bounded by resource limits.
    - Project continuity is recognized and prioritized automatically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from core.contracts.context import NavContext, Project
from core.contracts.memory import MemoryCapabilityInterface, MemoryQuery, MemoryRecord
from core.log import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# S13 semantic value constants
# ---------------------------------------------------------------------------
_LIFECYCLE_ACTIVE = "active"
_LIFECYCLE_SUPERSEDED = "superseded"
_LIFECYCLE_ARCHIVED = "archived"

_CONFIDENCE_EXPLICIT = "explicit"
_CONFIDENCE_OBSERVED = "observed"
_CONFIDENCE_INFERRED = "inferred"

_TYPE_DECISION = "decision"
_TYPE_PREFERENCE = "preference"
_TYPE_COMMITMENT = "commitment"
_TYPE_GOAL = "goal"
_TYPE_INSTRUCTION = "instruction"

_IMPORTANCE_LOW = "low"
_IMPORTANCE_NORMAL = "normal"
_IMPORTANCE_HIGH = "high"
_IMPORTANCE_CRITICAL = "critical"

_IMPORTANCE_RANK: dict[str, int] = {
    _IMPORTANCE_LOW: 1,
    _IMPORTANCE_NORMAL: 2,
    _IMPORTANCE_HIGH: 3,
    _IMPORTANCE_CRITICAL: 4,
}

# Default hard context budget limit in characters (~600 tokens)
DEFAULT_MAX_BUDGET_CHARS = 2500

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MemoryContextItem:
    """A single memory selected as contextually relevant."""

    memory_key: str
    value: Any
    memory_type: str
    importance: str
    confidence: str
    provenance: str
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResearchReferenceItem:
    """A reference to an external research finding relevant to context."""

    investigation_id: str
    query: str
    findings: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    timestamp: str = ""


@dataclass(frozen=True)
class ContextualSnapshot:
    """Enriched context: base NavContext + relevant memories + project continuity."""

    base_context: NavContext
    relevant_memories: tuple[MemoryContextItem, ...] = ()
    interaction_hint: str = ""
    timestamp: str = ""
    matched_project: Project | None = None
    research_references: tuple[ResearchReferenceItem, ...] = ()
    budget_limit_chars: int = DEFAULT_MAX_BUDGET_CHARS

    @property
    def has_enrichment(self) -> bool:
        """True if any memories were selected as contextually relevant."""
        return len(self.relevant_memories) > 0

    @property
    def has_continuity(self) -> bool:
        """True if any memories, project continuity, or research references exist."""
        return (
            len(self.relevant_memories) > 0
            or self.matched_project is not None
            or len(self.research_references) > 0
        )

    def formatted_prompt_block(self) -> str:
        """Format a bounded context prefix block for reasoning injection."""
        sections: list[str] = []
        pc = self.base_context.personal_context

        # 1. Project Continuity section (highest priority when project matched)
        if self.matched_project is not None:
            p = self.matched_project
            proj_lines = [
                f"Project: {p.name}",
                f"Status: {p.status}",
            ]
            if p.description:
                proj_lines.append(f"Description: {p.description}")
            if p.current_focus:
                proj_lines.append(f"Current Focus: {p.current_focus}")

            # Project-specific decisions
            proj_decisions = [
                m for m in self.relevant_memories
                if m.metadata.get("project_id") == p.project_id
                or p.project_id in m.tags
                or p.name.lower() in [t.lower() for t in m.tags]
            ]
            if proj_decisions:
                proj_lines.append("Established Architectural Decisions:")
                for d in proj_decisions:
                    proj_lines.append(f"  - {d.value}")

            sections.append("[Project Continuity]\n" + "\n".join(proj_lines))

        # 2. General Personal Context (if not already covered by matched project)
        elif pc is not None:
            lines: list[str] = []
            if pc.current_focus and pc.current_focus.topic:
                lines.append(f"Current Focus: {pc.current_focus.topic} ({pc.current_focus.activity})")
            for proj in pc.projects:
                lines.append(f"Active Project: {proj.name} - {proj.description}")
            for goal in pc.goals:
                lines.append(f"Active Goal: {goal.description}")
            for comm in pc.commitments:
                lines.append(f"Commitment: {comm.description}")
            if lines:
                sections.append("[User Personal Context]\n" + "\n".join(lines))

        # 3. Relevant Decisions & Memories (excluding already rendered project decisions)
        rendered_keys = {
            m.memory_key for m in self.relevant_memories
            if self.matched_project and (
                m.metadata.get("project_id") == self.matched_project.project_id
                or self.matched_project.project_id in m.tags
                or self.matched_project.name.lower() in [t.lower() for t in m.tags]
            )
        }
        remaining_mems = [m for m in self.relevant_memories if m.memory_key not in rendered_keys]
        if remaining_mems:
            mem_lines = [f"- [{m.memory_type.upper()}] {m.value}" for m in remaining_mems]
            sections.append("[Relevant Decisions & Memories]\n" + "\n".join(mem_lines))

        # 4. Relevant Research References
        if self.research_references:
            ref_lines: list[str] = []
            for ref in self.research_references:
                for finding in ref.findings:
                    ref_lines.append(f"- (Evidence: {ref.query}): {finding}")
                if ref.sources:
                    ref_lines.append(f"  Sources: {', '.join(ref.sources[:2])}")
            if ref_lines:
                sections.append("[Relevant Research References]\n" + "\n".join(ref_lines))

        full_text = "\n\n".join(sections)
        # Enforce budget limit
        if len(full_text) > self.budget_limit_chars:
            full_text = full_text[: self.budget_limit_chars - 3] + "..."
        return full_text


# ---------------------------------------------------------------------------
# S14 & S-NIM-05 Integrator
# ---------------------------------------------------------------------------


class MemoryContextIntegrator:
    """Bridge between Memory Intelligence, Context, and Research.

    Queries Memory for information relevant to the current context and
    interaction, producing a bounded ContextualSnapshot.
    """

    _CONTEXT_RELEVANT_TYPES: frozenset[str] = frozenset(
        {
            _TYPE_PREFERENCE,
            _TYPE_DECISION,
            _TYPE_GOAL,
            _TYPE_COMMITMENT,
            _TYPE_INSTRUCTION,
        }
    )

    def __init__(
        self,
        memory: MemoryCapabilityInterface,
        research_store: Any | None = None,
    ) -> None:
        self._memory = memory
        self._research_store = research_store

    def build_snapshot(
        self,
        context: NavContext,
        interaction_hint: str = "",
        max_memories: int = 10,
        budget_limit_chars: int = DEFAULT_MAX_BUDGET_CHARS,
    ) -> ContextualSnapshot:
        """Build an enriched ContextualSnapshot."""
        now = datetime.now(timezone.utc).isoformat()
        matched_proj = self._match_project(context, interaction_hint)
        research_refs: list[ResearchReferenceItem] = []

        try:
            relevant = self._find_relevant_memories(
                context,
                interaction_hint,
                matched_proj,
                max_memories,
            )
        except Exception:
            logger.warning(
                "Memory context integration failed; returning un-enriched snapshot",
                exc_info=True,
            )
            relevant = []

        # Find research references if research store available or research session present
        try:
            research_refs = self._find_research_references(context, interaction_hint, matched_proj)
        except Exception:
            logger.warning("Research reference retrieval failed", exc_info=True)
            research_refs = []

        return ContextualSnapshot(
            base_context=context,
            relevant_memories=tuple(relevant),
            interaction_hint=interaction_hint,
            timestamp=now,
            matched_project=matched_proj,
            research_references=tuple(research_refs),
            budget_limit_chars=budget_limit_chars,
        )

    # ------------------------------------------------------------------
    # Project Continuity Recognition
    # ------------------------------------------------------------------

    def _match_project(self, context: NavContext, interaction_hint: str) -> Project | None:
        """Identify if the interaction hint references an ongoing project."""
        if not interaction_hint or context.personal_context is None:
            return None

        hint_lower = interaction_hint.lower()
        for proj in context.personal_context.projects:
            name_lower = proj.name.lower()
            id_lower = proj.project_id.lower()
            # Direct phrase match or word boundary match
            if name_lower in hint_lower or id_lower in hint_lower:
                return proj
        return None

    # ------------------------------------------------------------------
    # Memory Retrieval Pipeline
    # ------------------------------------------------------------------

    def _find_relevant_memories(
        self,
        context: NavContext,
        interaction_hint: str,
        matched_proj: Project | None,
        max_memories: int,
    ) -> list[MemoryContextItem]:
        """Full pipeline: extract -> query -> filter -> rank -> convert."""
        terms = self._extract_relevance_terms(context, interaction_hint, matched_proj)
        if not terms:
            return []

        candidates = self._query_candidates(terms, matched_proj)
        if not candidates:
            return []

        active = self._filter_active(candidates)
        if not active:
            return []

        ranked = self._rank(active, context, matched_proj)
        return [self._to_context_item(m) for m in ranked[:max_memories]]

    def _extract_relevance_terms(
        self,
        context: NavContext,
        interaction_hint: str,
        matched_proj: Project | None = None,
    ) -> list[str]:
        """Extract search terms from PersonalContext and interaction."""
        terms: list[str] = []
        if matched_proj is not None:
            terms.append(matched_proj.name)
            if matched_proj.current_focus:
                terms.append(matched_proj.current_focus)

        pc = context.personal_context
        if pc is not None:
            for project in pc.projects:
                if project.name and project.name not in terms:
                    terms.append(project.name)
                if project.current_focus and project.current_focus not in terms:
                    terms.append(project.current_focus)
            for goal in pc.goals:
                if goal.description:
                    terms.append(goal.description)
            for commitment in pc.commitments:
                if commitment.description:
                    terms.append(commitment.description)
            if pc.current_focus is not None:
                if pc.current_focus.topic:
                    terms.append(pc.current_focus.topic)
                if pc.current_focus.activity:
                    terms.append(pc.current_focus.activity)

        if interaction_hint:
            filler_pattern = r"\b(let's|continue|working|on|the|with|about|a|an|that|this|for|to)\b"
            cleaned_hint = re.sub(filler_pattern, "", interaction_hint, flags=re.IGNORECASE).strip()
            if cleaned_hint:
                terms.append(cleaned_hint)
                # Also include significant individual words (>= 3 chars) to catch cross-phrase matches
                tokens = [w.strip() for w in re.findall(r"[a-zA-Z0-9_\-]+", cleaned_hint) if len(w.strip()) >= 3]
                for tok in tokens:
                    if tok.lower() not in [t.lower() for t in terms]:
                        terms.append(tok)
            else:
                terms.append(interaction_hint)

        return terms

    def _query_candidates(
        self,
        terms: list[str],
        matched_proj: Project | None = None,
    ) -> list[MemoryRecord]:
        """Query memory for active candidates matching relevance terms."""
        seen_keys: set[str] = set()
        candidates: list[MemoryRecord] = []

        # If a project is matched, explicitly query memories tagged with that project
        if matched_proj is not None:
            proj_queries = [
                MemoryQuery(tags=[matched_proj.name.lower()], lifecycle_status=_LIFECYCLE_ACTIVE, limit=20),
                MemoryQuery(tags=[matched_proj.project_id.lower()], lifecycle_status=_LIFECYCLE_ACTIVE, limit=20),
                MemoryQuery(query_text=matched_proj.name, lifecycle_status=_LIFECYCLE_ACTIVE, limit=20),
            ]
            for pq in proj_queries:
                for rec in self._memory.retrieve(pq):
                    if rec.key not in seen_keys:
                        seen_keys.add(rec.key)
                        candidates.append(rec)

        # Query for general terms
        for term in terms:
            query = MemoryQuery(
                query_text=term,
                lifecycle_status=_LIFECYCLE_ACTIVE,
                limit=20,
            )
            results = self._memory.retrieve(query)
            for record in results:
                if record.key not in seen_keys:
                    seen_keys.add(record.key)
                    candidates.append(record)

        return candidates

    def _filter_active(self, records: list[MemoryRecord]) -> list[MemoryRecord]:
        """Remove superseded and archived memories."""
        return [
            r
            for r in records
            if r.metadata.get("lifecycle_status", _LIFECYCLE_ACTIVE) == _LIFECYCLE_ACTIVE
        ]

    def _rank(
        self,
        records: list[MemoryRecord],
        context: NavContext,
        matched_proj: Project | None = None,
    ) -> list[MemoryRecord]:
        """Rank memories by contextual relevance, project attribution, and S13 semantics."""

        def _score(record: MemoryRecord) -> float:
            score = 0.0
            meta = record.metadata

            # Project priority boost
            if matched_proj is not None:
                record_proj_id = meta.get("project_id")
                record_tags = {t.lower() for t in record.tags}
                if (
                    record_proj_id == matched_proj.project_id
                    or matched_proj.project_id.lower() in record_tags
                    or matched_proj.name.lower() in record_tags
                ):
                    score += 15.0

            # Importance weight (S13)
            importance = meta.get("importance", _IMPORTANCE_NORMAL)
            score += _IMPORTANCE_RANK.get(importance, 2) * 2.0

            # Confidence weight (S13)
            confidence = meta.get("confidence", _CONFIDENCE_EXPLICIT)
            if confidence == _CONFIDENCE_EXPLICIT:
                score += 3.0
            elif confidence == _CONFIDENCE_OBSERVED:
                score += 2.0
            elif confidence == _CONFIDENCE_INFERRED:
                score += 1.0

            # Type relevance
            mem_type = meta.get("memory_type", "fact")
            if mem_type == _TYPE_DECISION:
                score += 4.0
            elif mem_type in self._CONTEXT_RELEVANT_TYPES:
                score += 2.0

            # Tag overlap with context dimensions
            if context.personal_context is not None:
                context_terms: set[str] = set()
                for p in context.personal_context.projects:
                    if p.name:
                        context_terms.add(p.name.lower())
                focus = context.personal_context.current_focus
                if focus is not None and focus.topic:
                    context_terms.add(focus.topic.lower())
                rec_tags = {t.lower() for t in record.tags}
                overlap = len(context_terms & rec_tags)
                score += overlap * 1.5

            return score

        return sorted(records, key=_score, reverse=True)

    def _to_context_item(self, record: MemoryRecord) -> MemoryContextItem:
        """Convert a MemoryRecord to a MemoryContextItem."""
        meta = record.metadata
        return MemoryContextItem(
            memory_key=record.key,
            value=record.value,
            memory_type=meta.get("memory_type", "fact"),
            importance=meta.get("importance", _IMPORTANCE_NORMAL),
            confidence=meta.get("confidence", _CONFIDENCE_EXPLICIT),
            provenance=meta.get("provenance", ""),
            tags=list(record.tags),
            metadata=dict(meta),
        )

    # ------------------------------------------------------------------
    # Research References Integration
    # ------------------------------------------------------------------

    def _find_research_references(
        self,
        context: NavContext,
        interaction_hint: str,
        matched_proj: Project | None = None,
    ) -> list[ResearchReferenceItem]:
        """Find relevant research conclusions without duplicating databases."""
        refs: list[ResearchReferenceItem] = []

        # 1. Check active research session in NavContext
        if context.research is not None and context.research.recent_findings:
            refs.append(
                ResearchReferenceItem(
                    investigation_id=context.research.session_id,
                    query=context.research.root_query,
                    findings=context.research.recent_findings[:3],
                    sources=context.research.source_ids[:3],
                )
            )

        # 2. Check research store if provided
        if self._research_store is not None and hasattr(self._research_store, "find_by_topic"):
            query_term = matched_proj.name if matched_proj else interaction_hint
            if query_term:
                store_results = self._research_store.find_by_topic(query_term)
                for item in store_results[:2]:
                    refs.append(item)

        return refs


