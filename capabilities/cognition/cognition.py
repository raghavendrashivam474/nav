"""Cognition capability — NAV's primary reasoning engine.

S1: Stub that echoed the prompt.
S3: Real AI-powered cognition via the AIGateway contract.
S6: Optional memory integration — retrieves context and handles explicit remember/forget.
S-NIM-01: Multi-dimensional context integration with MemoryContextIntegrator and ContextManager.
"""
from __future__ import annotations

import re
import uuid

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

        # Explicit memory commands
        if self._memory is not None:
            memory_response = self._handle_memory(request, prompt)
            if memory_response is not None:
                return memory_response

        if self._gateway is None:
            return self._stub_response(request, prompt)

        return self._ai_response(request, prompt)

    def _handle_memory(self, request: Request, prompt: str) -> Response | None:
        assert self._memory is not None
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

    def _do_remember(self, request: Request, prompt: str) -> Response:
        assert self._memory is not None
        m = re.search(r"\bremember\s+(?:that\s+)?(.+)", prompt, re.IGNORECASE)
        content = m.group(1).strip().rstrip(".") if m else prompt.strip()
        key = f"mem_{uuid.uuid4().hex[:12]}"
        record = MemoryRecord(
            key=key,
            value=content,
            tags=["user", "conversation"],
            metadata={
                "source": "explicit_remember",
                "importance": "high",
                "confidence": "explicit",
            },
        )
        ok = self._memory.store(record)
        reply = "Remembered." if ok else "I couldn't store that memory."
        logger.info("Memory stored via cognition: %s (ok=%s)", key, ok)
        return Response(
            request_id=request.request_id,
            data={"reply": reply, "memory_key": key},
            success=ok,
        )

    def _do_forget(self, request: Request, prompt: str) -> Response:
        assert self._memory is not None
        cleaned = (
            re.sub(
                r"\bforget\s+(?:that|this|everything\s+about)?\s*",
                "",
                prompt,
                flags=re.IGNORECASE,
            )
            .strip()
            .rstrip("?!.")
        )
        if cleaned:
            results = self._memory.retrieve(MemoryQuery(query_text=cleaned, limit=1))
        else:
            results = self._memory.retrieve(MemoryQuery(limit=1))

        if not results:
            return Response(
                request_id=request.request_id,
                data={"reply": "I don't have a matching memory to forget."},
                success=True,
            )

        target = results[0]
        ok = self._memory.forget(target.key)
        reply = "Forgotten." if ok else "I couldn't remove that memory."
        logger.info("Memory forgotten via cognition: %s (ok=%s)", target.key, ok)
        return Response(
            request_id=request.request_id,
            data={"reply": reply, "memory_key": target.key},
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

        # Build enriched context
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
            pc = ctx.personal_context
            if pc is not None:
                lines: list[str] = []
                if pc.current_focus and pc.current_focus.topic:
                    lines.append(
                    f"Current Focus: {pc.current_focus.topic} ({pc.current_focus.activity})"
                )
                for proj in pc.projects:
                    lines.append(f"Active Project: {proj.name} - {proj.description}")
                for goal in pc.goals:
                    lines.append(f"Active Goal: {goal.description}")
                for comm in pc.commitments:
                    lines.append(f"Commitment: {comm.description}")

                if lines:
                    blocks.append("[User Personal Context]\n" + "\n".join(lines))

            # S14 memory integration via snapshot
            if self._context_integrator is not None:
                snapshot = self._context_integrator.build_snapshot(
                    context=ctx,
                    interaction_hint=prompt,
                    max_memories=5,
                )
                if snapshot.relevant_memories:
                    mem_lines = [f"- {m.value}" for m in snapshot.relevant_memories]
                    blocks.append("[Relevant Memories]\n" + "\n".join(mem_lines))

        # Fallback to direct memory query if context integrator is not configured
        if not blocks and self._memory is not None:
            try:
                results = self._memory.retrieve(MemoryQuery(query_text=prompt[:100], limit=5))
                if results:
                    mem_lines = [f"- {r.value}" for r in results]
                    joined_mems = "\n".join(mem_lines)
                    mem_block = f"[Relevant memories from previous conversations]\n{joined_mems}"
                    blocks.append(mem_block)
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
