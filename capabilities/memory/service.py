"""Memory service layer.

Sits between the Capability interface and the storage Repository.
Owns persistence-decision logic (what deserves to be remembered).
S13: Semantic defaults, supersede lifecycle, contradiction detection.
S-NIM-05: Update detection, project-scoped memory creation, and ambiguity handling.
"""

from __future__ import annotations

import re
import uuid
from typing import Any
from capabilities.memory.repository import MemoryRepository
from capabilities.memory.semantics import (
    DEFAULT_TYPE,
    META_CONFIDENCE,
    META_IMPORTANCE,
    META_LIFECYCLE,
    META_PROJECT_ID,
    META_PROVENANCE,
    META_SUPERSEDED_BY,
    META_SUPERSEDES,
    META_TYPE,
    Confidence,
    Importance,
    LifecycleStatus,
    MemoryType,
    apply_defaults,
)
from core.contracts.memory import MemoryCapabilityInterface, MemoryQuery, MemoryRecord
from core.log import get_logger

logger = get_logger(__name__)


class MemoryService(MemoryCapabilityInterface):
    """High-level memory operations backed by a replaceable repository."""

    def __init__(self, repository: MemoryRepository) -> None:
        self._repo = repository
        self._repo.initialize()

    # ------------------------------------------------------------------
    # MemoryCapabilityInterface
    # ------------------------------------------------------------------

    def store(self, record: MemoryRecord) -> bool:
        enriched_meta = apply_defaults(record.metadata)
        enriched = MemoryRecord(
            key=record.key,
            value=record.value,
            tags=record.tags,
            metadata=enriched_meta,
        )
        ok = self._repo.save(enriched)
        if ok:
            logger.info(
                "Memory stored: %s [type=%s importance=%s confidence=%s]",
                enriched.key,
                enriched_meta.get("memory_type"),
                enriched_meta.get("importance"),
                enriched_meta.get("confidence"),
            )
        return ok

    def retrieve(self, query: MemoryQuery) -> list[MemoryRecord]:
        results = self._repo.find(query)
        logger.debug("Memory retrieve returned %d result(s)", len(results))
        return results

    def update(self, record: MemoryRecord) -> bool:
        enriched_meta = apply_defaults(record.metadata)
        enriched = MemoryRecord(
            key=record.key,
            value=record.value,
            tags=record.tags,
            metadata=enriched_meta,
        )
        ok = self._repo.replace(enriched)
        if ok:
            logger.info("Memory updated: %s", enriched.key)
        return ok

    def forget(self, key: str) -> bool:
        ok = self._repo.delete(key)
        if ok:
            logger.info("Memory forgotten: %s", key)
        return ok

    # ------------------------------------------------------------------
    # S13 & S-NIM-05: Lifecycle — Supersede & Project Association
    # ------------------------------------------------------------------

    def supersede(self, old_key: str, new_record: MemoryRecord) -> bool:
        """Replace an existing memory with a new version while preserving provenance."""
        old = self._repo.get(old_key)
        if old is None:
            logger.warning("Cannot supersede: key %s not found", old_key)
            return False

        old_meta = dict(old.metadata)
        old_meta[META_LIFECYCLE] = LifecycleStatus.SUPERSEDED.value
        old_meta[META_SUPERSEDED_BY] = new_record.key
        marked_old = MemoryRecord(key=old.key, value=old.value, tags=old.tags, metadata=old_meta)
        if not self._repo.replace(marked_old):
            return False

        new_meta = apply_defaults(new_record.metadata)
        new_meta[META_SUPERSEDES] = old_key
        # Preserve project association if not explicitly provided
        if META_PROJECT_ID not in new_meta and META_PROJECT_ID in old_meta:
            new_meta[META_PROJECT_ID] = old_meta[META_PROJECT_ID]

        enriched_new = MemoryRecord(
            key=new_record.key,
            value=new_record.value,
            tags=new_record.tags,
            metadata=new_meta,
        )
        ok = self._repo.save(enriched_new)
        if ok:
            logger.info("Memory superseded: %s -> %s", old_key, new_record.key)
        return ok

    def store_project_decision(
        self,
        project_id: str,
        content: str,
        tags: list[str] | None = None,
        key: str | None = None,
    ) -> MemoryRecord:
        """Store an explicitly established project architectural decision."""
        mem_key = key or f"dec_{uuid.uuid4().hex[:12]}"
        combined_tags = list(set(["project", project_id, "decision"] + (tags or [])))
        record = MemoryRecord(
            key=mem_key,
            value=content,
            tags=combined_tags,
            metadata={
                META_TYPE: MemoryType.DECISION.value,
                META_IMPORTANCE: Importance.HIGH.value,
                META_CONFIDENCE: Confidence.EXPLICIT.value,
                META_PROVENANCE: "project_decision",
                META_PROJECT_ID: project_id,
            },
        )
        self.store(record)
        return record

    # ------------------------------------------------------------------
    # S13: Contradiction Detection
    # ------------------------------------------------------------------

    def detect_contradictions(self, record: MemoryRecord) -> list[MemoryRecord]:
        """Find active memories that potentially contradict *record*."""
        mem_type = record.metadata.get(META_TYPE, DEFAULT_TYPE)
        candidates = self._repo.find(
            MemoryQuery(
                memory_type=mem_type,
                lifecycle_status=LifecycleStatus.ACTIVE.value,
                limit=100,
            )
        )
        record_tags = set(record.tags)
        contradictions: list[MemoryRecord] = []
        for c in candidates:
            if c.key == record.key:
                continue
            if record_tags and record_tags & set(c.tags):
                if c.value != record.value:
                    contradictions.append(c)
        if contradictions:
            logger.info(
                "Potential contradictions for %s: %d found",
                record.key,
                len(contradictions),
            )
        return contradictions

    # ------------------------------------------------------------------
    # S6 & S-NIM-05: Persistence-decision helpers
    # ------------------------------------------------------------------

    @staticmethod
    def is_memory_request(text: str) -> bool:
        """Detect explicit user intent to store a memory."""
        patterns = [
            r"\bremember\s+(?:that\s+)?",
            r"\bsave\s+(?:this|that)\b",
            r"\bkeep\s+in\s+mind\b",
            r"\bnote\s+that\b",
        ]
        lower = text.lower()
        return any(re.search(p, lower) for p in patterns)

    @staticmethod
    def extract_memory_content(text: str) -> str:
        """Pull the memorable content out of an explicit request."""
        patterns = [
            r"\bremember\s+that\s+(.+)",
            r"\bremember\s+(.+)",
            r"\bkeep\s+in\s+mind\s+(?:that\s+)?(.+)",
            r"\bnote\s+that\s+(.+)",
            r"\bsave\s+(?:this|that)\s*[:\-]?\s*(.+)",
        ]
        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                return m.group(1).strip().rstrip(".")
        return text.strip()

    @staticmethod
    def is_forget_request(text: str) -> bool:
        """Detect explicit user intent to delete a memory."""
        return bool(re.search(r"\bforget\b", text, re.IGNORECASE))

    @staticmethod
    def extract_forget_query(text: str) -> str:
        """Extract search terms from a forget request."""
        cleaned = re.sub(
            r"\bforget\s+(?:that|this|everything\s+about)?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"^(?:the\s+)?(?:preference|decision|memory|note|fact)\s+(?:about|regarding|on)\s+",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        return cleaned.strip().rstrip("?!.").strip()

    @staticmethod
    def is_update_request(text: str) -> bool:
        """Detect user intent to update or supersede a previous decision/memory."""
        patterns = [
            r"\bwe(?:'re| are)\s+no\s+longer\s+using\b.*\bupdate\b",
            r"\bupdate\s+(?:that|the)?\s*decision\b",
            r"\bupdate\s+decision\b",
            r"\bchange\s+(?:that|the)?\s*decision\b",
            r"\bupdate\s+my\s+preference\b",
            r"\bupdate\s+that\b",
        ]
        lower = text.lower()
        return any(re.search(p, lower) for p in patterns)

    @staticmethod
    def extract_update_details(text: str) -> tuple[str, str]:
        """Extract (target_query, new_content) from an update instruction.
        
        Examples:
            "We're no longer using the old architecture. Update that decision to terminal-first."
            -> target_query: "architecture", new_content: "terminal-first"
            "Update that decision: Primary environment is QEMU."
            -> target_query: "decision", new_content: "Primary environment is QEMU."
        """
        # Pattern 1: "We're no longer using <target>. Update that decision to <new>."
        m = re.search(
            r"we(?:'re| are)\s+no\s+longer\s+using\s+([^.]+)\.\s*update\s+(?:that\s+)?(?:decision\s+)?(?:to|with)?\s*[:\-]?\s*(.+)",
            text,
            re.IGNORECASE,
        )
        if m:
            target = m.group(1).strip()
            new_val = m.group(2).strip().lstrip(":- ").rstrip(".")
            return target, new_val

        # Pattern 2: "Update that decision to <new>" or "Update that decision: <new>"
        m2 = re.search(
            r"update\s+(?:that\s+)?decision\s*(?:to|:|-)?\s*(.+)",
            text,
            re.IGNORECASE,
        )
        if m2:
            return "decision", m2.group(1).strip().rstrip(".")

        # Pattern 3: "Update that to <new>"
        m3 = re.search(
            r"update\s+that\s+to\s+(.+)",
            text,
            re.IGNORECASE,
        )
        if m3:
            return "", m3.group(1).strip().rstrip(".")

        return "", text.strip()

