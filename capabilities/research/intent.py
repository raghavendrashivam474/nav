"""Research intent assessment and conversational response formatting — S-NIM-04.

Determines whether a user utterance in the conversation runtime should be
answered directly via Cognition or routed through the Research pipeline, and
formats structured ResearchResult data into an evidence-grounded response with
clear source citations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any

from capabilities.research.continuity import ResearchContinuityResolver
from core.contracts.context import ResearchSessionContext
from core.contracts.research import ContinuationIntent

RESEARCH_TRIGGER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\s*(?:please\s+)?(?:can\s+you\s+|could\s+you\s+)?research\b", re.IGNORECASE),
    re.compile(r"^\s*(?:please\s+)?(?:can\s+you\s+|could\s+you\s+)?investigate\b", re.IGNORECASE),
    re.compile(
        r"\b(?:conduct|perform|do|start|run)\s+(?:a\s+|an\s+|some\s+)?(?:deep\s+)?(?:research|investigation)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfind\s+(?:reliable\s+|primary\s+|credible\s+|external\s+|recent\s+)?sources?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:search|look\s+up)\s+(?:for\s+)?(?:the\s+)?(?:latest|recent|current)\s+(?:developments?|advances?|state|research|papers?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:what\s+are\s+the\s+)?latest\s+developments?\s+in\b", re.IGNORECASE),
    re.compile(r"\binvestigate\s+whether\b", re.IGNORECASE),
    re.compile(
        r"^\s*(?:please\s+)?compare\s+.+\b(?:architectures?|approaches?|runtimes?|ecosystems?|languages?|frameworks?|systems?|electrolytes?|protocols?)\b",
        re.IGNORECASE,
    ),
)

RETAIN_FINDINGS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:retain|save|remember|store|keep)\s+(?:the\s+)?(?:useful\s+|key\s+)?findings?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bfor\s+our\s+project\b.*\b(?:retain|save|remember)\b", re.IGNORECASE),
)

CLARIFICATION_BARE_COMMANDS: frozenset[str] = frozenset(
    {
        "research",
        "research this",
        "research it",
        "investigate",
        "investigate this",
        "investigate it",
        "find sources",
        "compare",
        "compare these",
    }
)


class ResearchIntentOutcome(str, Enum):
    """Outcome of evaluating whether a conversational turn requires research."""

    DIRECT = "direct"
    RESEARCH = "research"
    CLARIFICATION_REQUIRED = "clarification_required"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class IntentAssessment:
    """Result of evaluating a user message for research intent."""

    outcome: ResearchIntentOutcome
    cleaned_question: str
    save_to_memory: bool = False
    continuation_intent: ContinuationIntent = ContinuationIntent.NEW
    reason: str = ""


class ResearchIntentEvaluator:
    """Evaluates user prompts to decide between direct response and research."""

    def __init__(self) -> None:
        self._continuity = ResearchContinuityResolver()

    def assess(
        self,
        prompt: str,
        active_research_context: ResearchSessionContext | None = None,
        research_available: bool = True,
    ) -> IntentAssessment:
        text = prompt.strip()
        if not text:
            return IntentAssessment(
                outcome=ResearchIntentOutcome.DIRECT,
                cleaned_question="",
                reason="Empty prompt",
            )

        normalized = re.sub(r"[?!.]+$", "", text.lower()).strip()

        # 1. Check if the user gave an underspecified research command without prior context
        if normalized in CLARIFICATION_BARE_COMMANDS and active_research_context is None:
            return IntentAssessment(
                outcome=ResearchIntentOutcome.CLARIFICATION_REQUIRED,
                cleaned_question=text,
                reason="Research requested without specifying a topic or question.",
            )

        # 2. Check multi-turn research continuity (DEEPEN, FOCUS, PROVENANCE)
        if active_research_context is not None:
            cont_intent, _ = self._continuity.resolve(text, active_research_context)
            if cont_intent in (
                ContinuationIntent.DEEPEN,
                ContinuationIntent.FOCUS,
                ContinuationIntent.PROVENANCE,
            ):
                if not research_available:
                    return IntentAssessment(
                        outcome=ResearchIntentOutcome.UNAVAILABLE,
                        cleaned_question=text,
                        continuation_intent=cont_intent,
                        reason="Research capability is not available.",
                    )
                return IntentAssessment(
                    outcome=ResearchIntentOutcome.RESEARCH,
                    cleaned_question=text,
                    save_to_memory=self._wants_memory_retention(text),
                    continuation_intent=cont_intent,
                    reason=f"Matched research continuation intent: {cont_intent.value}",
                )

        # 3. Check explicit or contextual research triggers
        is_research = any(p.search(text) for p in RESEARCH_TRIGGER_PATTERNS)
        if is_research:
            if not research_available:
                return IntentAssessment(
                    outcome=ResearchIntentOutcome.UNAVAILABLE,
                    cleaned_question=text,
                    reason="Research capability is currently unavailable.",
                )
            return IntentAssessment(
                outcome=ResearchIntentOutcome.RESEARCH,
                cleaned_question=text,
                save_to_memory=self._wants_memory_retention(text),
                continuation_intent=ContinuationIntent.NEW,
                reason="Prompt matched research investigation criteria.",
            )

        return IntentAssessment(
            outcome=ResearchIntentOutcome.DIRECT,
            cleaned_question=text,
            reason="Direct conversational response appropriate.",
        )

    @staticmethod
    def _wants_memory_retention(text: str) -> bool:
        return any(p.search(text) for p in RETAIN_FINDINGS_PATTERNS)


def format_research_response(data: dict[str, Any]) -> str:
    """Format serialized ResearchCapability response data into a rich, source-attributed reply."""
    if data.get("continuation_intent") == "provenance":
        reply = str(data.get("reply", ""))
        findings_list = data.get("findings", [])
        source_ids = data.get("source_ids", [])
        parts = [reply]
        if findings_list:
            parts.append("\n**Key Findings in Session:**")
            for idx, f in enumerate(findings_list, 1):
                parts.append(f"{idx}. {f}")
        if source_ids:
            parts.append(f"\n**Tracked Source IDs:** {', '.join(str(s) for s in source_ids)}")
        return "\n".join(parts)

    sections: list[str] = []

    # 1. Executive Answer / Summary
    summary = str(data.get("reply", "")).strip()
    if summary:
        sections.append(summary)

    # Build mapping from evidence_id -> source_id and source_id -> citation index
    sources: list[dict[str, Any]] = list(data.get("sources", []))
    evidence_list: list[dict[str, Any]] = list(data.get("evidence", []))

    source_index_map: dict[str, int] = {}
    for idx, src in enumerate(sources, 1):
        sid = str(src.get("source_id", ""))
        if sid:
            source_index_map[sid] = idx

    evidence_to_source_idx: dict[str, int] = {}
    for ev in evidence_list:
        eid = str(ev.get("evidence_id", ""))
        sid = str(ev.get("source_id", ""))
        if eid and sid in source_index_map:
            evidence_to_source_idx[eid] = source_index_map[sid]

    def _cite_tag(evidence_ids: list[str]) -> str:
        indices = sorted(
            {evidence_to_source_idx[eid] for eid in evidence_ids if eid in evidence_to_source_idx}
        )
        if not indices and sources:
            return " [1]"
        if not indices:
            return ""
        return " " + "".join(f"[{i}]" for i in indices)

    # 2. Supported Findings
    findings: list[dict[str, Any]] = list(data.get("findings", []))
    if findings:
        lines = ["**Key Findings:**"]
        for f in findings:
            stmt = str(f.get("statement", "")).strip()
            eids = [str(x) for x in f.get("evidence_ids", [])]
            notes = f.get("notes")
            cite = _cite_tag(eids)
            line = f"- {stmt}{cite}"
            if notes:
                line += f" *({notes})*"
            lines.append(line)
        sections.append("\n".join(lines))

    # 3. Conflicting Evidence
    conflicts: list[dict[str, Any]] = list(data.get("conflicts", []))
    if conflicts:
        lines = ["**Conflicting Evidence & Tradeoffs:**"]
        for c in conflicts:
            stmt = str(c.get("statement", "")).strip()
            eids = [str(x) for x in c.get("evidence_ids", [])]
            cite = _cite_tag(eids)
            lines.append(f"- {stmt}{cite}")
        sections.append("\n".join(lines))

    # 4. Uncertainties & Caveats
    uncertainties: list[dict[str, Any]] = list(data.get("uncertainties", []))
    if uncertainties:
        lines = ["**Evidence & Uncertainties:**"]
        for u in uncertainties[:5]:
            stmt = str(u.get("statement", "")).strip()
            eids = [str(x) for x in u.get("evidence_ids", [])]
            cite = _cite_tag(eids)
            lines.append(f"- {stmt}{cite}")
        sections.append("\n".join(lines))

    # 5. Open Questions / Limitations
    open_questions: list[str] = [str(q) for q in data.get("open_questions", [])]
    if open_questions:
        lines = ["**Open Questions & Limitations:**"]
        for q in open_questions[:3]:
            lines.append(f"- {q}")
        sections.append("\n".join(lines))

    # 6. Sources & Citations
    if sources:
        lines = ["**Sources:**"]
        for idx, src in enumerate(sources, 1):
            title = str(src.get("title") or src.get("url") or f"Source {idx}").strip()
            url = str(src.get("url", "")).strip()
            status = str(src.get("status", "retrieved"))
            publisher = src.get("publisher")
            pub_str = f" ({publisher})" if publisher else ""
            if status == "failed":
                lines.append(f"[{idx}] {title}{pub_str} — {url} *(retrieval failed)*")
            else:
                lines.append(f"[{idx}] {title}{pub_str} — {url}")
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
