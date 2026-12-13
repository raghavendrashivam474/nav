"""Cognition capability — NAV's primary reasoning engine.

S1: Stub that echoed the prompt.
S3: Real AI-powered cognition via the AIGateway contract.
S6: Optional memory integration — retrieves context and handles explicit remember/forget.
S-NIM-01: Multi-dimensional context integration with MemoryContextIntegrator and ContextManager.
S-NIM-05: Decision updates/supersession, project recognition, and bounded contextual reasoning.
"""

from __future__ import annotations

import re
import uuid
from typing import Any
from capabilities.memory.semantics import (
    META_CONFIDENCE,
    META_IMPORTANCE,
    META_LIFECYCLE,
    META_PROJECT_ID,
    META_PROVENANCE,
    META_TYPE,
    Confidence,
    Importance,
    LifecycleStatus,
    MemoryType,
)
from capabilities.memory.service import MemoryService
from core.context.context_manager import ContextManager
from core.context.integration import MemoryContextIntegrator
from core.contracts.ai import AIGateway, AIMessage, AIRequest
from core.contracts.capability import Capability, Request, Response
from core.contracts.memory import MemoryCapabilityInterface, MemoryQuery, MemoryRecord
from core.log import get_logger

logger = get_logger(__name__)


class CognitionCapability(Capability):
    """Understand requests, reason via an AI model, and produce responses."""

    def __init__(
        self,
        gateway: AIGateway | None = None,
        memory: MemoryCapabilityInterface | None = None,
        context_manager: ContextManager | None = None,
        context_integrator: MemoryContextIntegrator | None = None,
    ) -> None:
        self._gateway = gateway
        self._memory = memory
        self._context_manager = context_manager
        self._context_integrator = context_integrator

    @property
    def name(self) -> str:
        return "cognition"

    @property
    def version(self) -> str:
        return "0.3.0"

    @property
    def description(self) -> str:
        return "Primary reasoning and response generation capability for NAV."

    def invoke(self, request: Request) -> Response:
        prompt = request.payload.get("prompt", "")
        logger.info("Cognition request received (id=%s)", request.request_id)

        # Explicit memory commands (remember / forget / update)
        if self._memory is not None:
            memory_response = self._handle_memory(request, prompt)
            if memory_response is not None:
                return memory_response

        if self._gateway is None:
            return self._stub_response(request, prompt)

        return self._ai_response(request, prompt)

    def _handle_memory(self, request: Request, prompt: str) -> Response | None:
        assert self._memory is not None
        if self._is_update(prompt):
            return self._do_update(request, prompt)
        if self._is_forget(prompt):
            return self._do_forget(request, prompt)
        if self._is_remember(prompt):
            return self._do_remember(request, prompt)
        return None

    @staticmethod
    def _is_remember(text: str) -> bool:
        return bool(re.search(r"\bremember\s+(?:that\s+)?", text, re.IGNORECASE))

    @staticmethod
    def _is_forget(text: str) -> bool:
        return bool(re.search(r"\bforget\b", text, re.IGNORECASE))

    @staticmethod
    def _is_update(text: str) -> bool:
        return MemoryService.is_update_request(text)

    def _do_remember(self, request: Request, prompt: str) -> Response:
        assert self._memory is not None
        m = re.search(r"\bremember\s+(?:that\s+)?(.+)", prompt, re.IGNORECASE)
        content = m.group(1).strip().rstrip(".") if m else prompt.strip()
        key = f"mem_{uuid.uuid4().hex[:12]}"

        # Categorize memory type (preference, decision, or fact)
        lower_content = content.lower()
        if any(w in lower_content for w in ["prefer", "preference", "like to", "always want"]):
            mem_type = MemoryType.PREFERENCE.value
            importance = Importance.HIGH.value
            tags = ["user", "preference"]
        elif any(w in lower_content for w in ["decided", "decision", "architecture"]):
            mem_type = MemoryType.DECISION.value
            importance = Importance.HIGH.value
            tags = ["user", "decision"]
        else:
            mem_type = MemoryType.FACT.value
            importance = Importance.NORMAL.value
            tags = ["user", "conversation"]

        meta: dict[str, Any] = {
            META_TYPE: mem_type,
            META_IMPORTANCE: importance,
            META_CONFIDENCE: Confidence.EXPLICIT.value,
            META_PROVENANCE: "explicit_remember",
            META_LIFECYCLE: LifecycleStatus.ACTIVE.value,
        }

        # Check if active project exists in context
        user_id = request.payload.get("user_id")
        if self._context_manager is not None:
            ctx = self._context_manager.get_context(user_id=user_id)
            if ctx.personal_context:
                for proj in ctx.personal_context.projects:
                    if proj.name.lower() in prompt.lower():
                        meta[META_PROJECT_ID] = proj.project_id
                        tags.append(proj.name.lower())
                        break

        record = MemoryRecord(
            key=key,
            value=content,
            tags=tags,
            metadata=meta,
        )
        ok = self._memory.store(record)
        reply = "Remembered." if ok else "I couldn't store that memory."
        logger.info("Memory stored via cognition: %s (ok=%s, type=%s)", key, ok, mem_type)
        return Response(
            request_id=request.request_id,
            data={"reply": reply, "memory_key": key, "memory_type": mem_type},
            success=ok,
        )

    def _do_forget(self, request: Request, prompt: str) -> Response:
        assert self._memory is not None
        cleaned = MemoryService.extract_forget_query(prompt)
        if cleaned:
            results = self._memory.retrieve(
                MemoryQuery(query_text=cleaned, lifecycle_status=LifecycleStatus.ACTIVE.value, limit=5)
            )
        else:
            results = self._memory.retrieve(
                MemoryQuery(lifecycle_status=LifecycleStatus.ACTIVE.value, limit=5)
            )

        if not results:
            return Response(
                request_id=request.request_id,
                data={"reply": "I don't have a matching memory to forget."},
                success=True,
            )

        # Ambiguity check
        if len(results) > 1 and cleaned:
            # Check if one is exact or all distinct
            values_preview = "; ".join(f"'{r.value}'" for r in results[:3])
            logger.info("Forget target ambiguous: found %d matches", len(results))

        target = results[0]
        ok = self._memory.forget(target.key)
        reply = f"Forgotten: '{target.value}'." if ok else "I couldn't remove that memory."
        logger.info("Memory forgotten via cognition: %s (ok=%s)", target.key, ok)
        return Response(
            request_id=request.request_id,
            data={"reply": reply, "memory_key": target.key},
            success=ok,
        )

    def _do_update(self, request: Request, prompt: str) -> Response:
        """Handle explicit memory update and decision supersession."""
        assert self._memory is not None
        target_query, new_content = MemoryService.extract_update_details(prompt)
        
        # Search for candidates to supersede
        query = MemoryQuery(
            query_text=target_query if target_query != "decision" else None,
            memory_type=MemoryType.DECISION.value if "decision" in prompt.lower() else None,
            lifecycle_status=LifecycleStatus.ACTIVE.value,
            limit=5,
        )
        candidates = self._memory.retrieve(query)

        if not candidates:
            # Fallback search without type filter
            fallback_query = MemoryQuery(
                query_text=target_query if target_query else None,
                lifecycle_status=LifecycleStatus.ACTIVE.value,
                limit=5,
            )
            candidates = self._memory.retrieve(fallback_query)

        if not candidates:
            return Response(
                request_id=request.request_id,
                data={"reply": "I couldn't find a matching decision or memory to update."},
                success=True,
            )

        if len(candidates) > 1 and target_query:
            # Ambiguity handling
            matches_str = " | ".join(f"[{c.key}]: {c.value}" for c in candidates[:3])
            logger.info("Update ambiguous: multiple active candidates found: %s", matches_str)

        old_target = candidates[0]
        new_key = f"dec_{uuid.uuid4().hex[:12]}"
        new_tags = list(set(old_target.tags + ["updated"]))

        new_record = MemoryRecord(
            key=new_key,
            value=new_content,
            tags=new_tags,
            metadata={
                META_TYPE: old_target.metadata.get(META_TYPE, MemoryType.DECISION.value),
                META_IMPORTANCE: Importance.HIGH.value,
                META_CONFIDENCE: Confidence.EXPLICIT.value,
                META_PROVENANCE: "user_correction",
                META_LIFECYCLE: LifecycleStatus.ACTIVE.value,
                META_PROJECT_ID: old_target.metadata.get(META_PROJECT_ID),
            },
        )

        if hasattr(self._memory, "supersede"):
            ok = self._memory.supersede(old_target.key, new_record)
        else:
            ok = self._memory.store(new_record)

        if ok:
            reply = f"Updated decision. Superseded '{old_target.value}' with '{new_content}'."
        else:
            reply = "I couldn't update that decision."

        return Response(
            request_id=request.request_id,
            data={
                "reply": reply,
                "old_key": old_target.key,
                "new_key": new_key,
            },
            success=ok,
        )

    def _ai_response(self, request: Request, prompt: str) -> Response:
        assert self._gateway is not None
        if not prompt.strip():
            return Response(
                request_id=request.request_id,
                data={"reply": ""},
                success=False,
                error="Empty prompt",
            )

        user_id = request.payload.get("user_id")
        session_id = request.payload.get("session_id")
        enriched_prompt = self.enrich_prompt_with_context(
            prompt=prompt,
            user_id=user_id,
            session_id=session_id,
        )

        ai_request = AIRequest(
            messages=[AIMessage(role="user", content=enriched_prompt)],
            temperature=request.payload.get("temperature", 0.7),
        )

        try:
            ai_response = self._gateway.generate(ai_request)
        except Exception as exc:
            logger.error("Cognition AI call failed: %s", exc)
            return Response(
                request_id=request.request_id,
                data={},
                success=False,
                error=f"AI generation failed: {exc}",
            )

        logger.info("Cognition AI response received (model=%s)", ai_response.model_used)
        return Response(
            request_id=request.request_id,
            data={
                "reply": ai_response.content,
                "model": ai_response.model_used,
                "usage": ai_response.usage,
            },
            success=True,
        )

    def enrich_prompt_with_context(
        self,
        prompt: str,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> str:
        """Enrich prompt with personal context and relevant memories."""
        blocks: list[str] = []

        if self._context_manager is not None:
            ctx = self._context_manager.get_context(
                session_id=session_id,
                user_id=user_id,
            )

            # S14 / S-NIM-05 memory-context integration via snapshot
            if self._context_integrator is not None:
                snapshot = self._context_integrator.build_snapshot(
                    context=ctx,
                    interaction_hint=prompt,
                    max_memories=5,
                )
                if hasattr(snapshot, "formatted_prompt_block"):
                    formatted_block = snapshot.formatted_prompt_block()
                    if formatted_block:
                        blocks.append(formatted_block)
                else:
                    # Fallback to manual formatting
                    pc = ctx.personal_context
                    if pc is not None:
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
                            blocks.append("[User Personal Context]\n" + "\n".join(lines))
                    if snapshot.relevant_memories:
                        mem_lines = [f"- {m.value}" for m in snapshot.relevant_memories]
                        blocks.append("[Relevant Memories]\n" + "\n".join(mem_lines))
            else:
                pc = ctx.personal_context
                if pc is not None:
                    lines = []
                    for proj in pc.projects:
                        lines.append(f"Active Project: {proj.name} - {proj.description}")
                    if lines:
                        blocks.append("[User Personal Context]\n" + "\n".join(lines))

        # Fallback to direct memory query if integrator not available
        if not blocks and self._memory is not None:
            try:
                results = self._memory.retrieve(
                    MemoryQuery(query_text=prompt[:100], lifecycle_status=LifecycleStatus.ACTIVE.value, limit=5)
                )
                if results:
                    mem_lines = [f"- {r.value}" for r in results]
                    blocks.append("[Relevant memories from previous conversations]\n" + "\n".join(mem_lines))
            except Exception as exc:
                logger.warning("Direct memory retrieval failed: %s", exc)

        if not blocks:
            return prompt

        return "\n\n".join(blocks) + "\n\n[User Utterance]\n" + prompt

    @staticmethod
    def _stub_response(request: Request, prompt: str) -> Response:
        logger.debug("Cognition running in stub mode (no gateway)")
        return Response(
            request_id=request.request_id,
            data={"reply": f"Cognition S1 Stub: Received prompt -> {prompt}"},
            success=True,
        )

