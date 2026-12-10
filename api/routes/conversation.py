"""Conversation message exchange and SSE streaming with durable ledger persistence (ADR-0027)."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from api.dependencies import get_container
from api.middleware.authentication import get_current_principal
from api.schemas.conversation import MessageListResponse, MessageRequest, MessageResponse
from core.contracts.ai import AIMessage, AIRequest
from core.contracts.capability import Request
from core.contracts.device import AuthenticatedPrincipal
from core.contracts.ledger import TurnRecord, TurnStatus
from runtime.application_container import ApplicationContainer

router = APIRouter(prefix="/sessions", tags=["conversation"])


@router.post(
    "/{session_id}/messages",
    response_model=MessageResponse,
)
async def send_message(
    session_id: str,
    body: MessageRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> MessageResponse | StreamingResponse:
    sess = container.session_manager.get_session(session_id)
    if sess is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found",
        )

    # 1. Update session & conversation context in context manager
    container.context_manager.update_conversation_context(conversation_id=session_id)

    # 2. Check explicit memory commands (remember / forget)
    memory_response = None
    if container.cognition_capability._memory is not None:
        cog_req = Request(
            request_id=f"req_{uuid.uuid4().hex[:12]}",
            payload={"prompt": body.text, "user_id": sess.user_id, "session_id": session_id},
        )
        memory_response = container.cognition_capability._handle_memory(cog_req, body.text)

    # 3. Enrich prompt using Cognition context integration
    enriched_input = container.cognition_capability.enrich_prompt_with_context(
        prompt=body.text,
        user_id=sess.user_id,
        session_id=session_id,
    )

    # 4. Add user turn to sliding-window buffer and durable ledger
    user_turn = sess.buffer.add_turn(role="user", content=body.text)
    user_turn_time = datetime.fromisoformat(user_turn.created_at)

    container.ledger_repo.append_turn(
        TurnRecord(
            turn_id=user_turn.turn_id,
            session_id=session_id,
            role="user",
            content=body.text,
            created_at=user_turn_time,
            device_id=principal.device_id,
            status=TurnStatus.COMPLETED,
        )
    )
    container.session_manager.touch_session(session_id)

    # 5. Build multi-turn context messages for AI Gateway
    turns = sess.buffer.get_turns()
    ai_messages: list[AIMessage] = []
    if enriched_input != body.text:
        context_prefix = enriched_input.replace(f"\n\n[User Utterance]\n{body.text}", "").strip()
        ai_messages.append(AIMessage(role="system", content=context_prefix))
    ai_messages.extend([AIMessage(role=t.role, content=t.content) for t in turns])
    ai_req = AIRequest(messages=ai_messages)

    if body.stream:
        # SSE Streaming Mode
        async def event_generator() -> AsyncIterator[str]:
            assistant_msg_id = f"msg_{uuid.uuid4().hex[:12]}"
            full_content_chunks: list[str] = []

            # Initial start event
            start_data = json.dumps({"message_id": assistant_msg_id, "session_id": session_id})
            yield f"event: start\ndata: {start_data}\n\n"

            turn_status = TurnStatus.COMPLETED
            try:
                if container.ai_gateway is not None:
                    async for token in container.ai_gateway.generate_stream(ai_req):
                        full_content_chunks.append(token)
                        data_payload = json.dumps({"token": token, "done": False})
                        yield f"event: token\ndata: {data_payload}\n\n"
                else:
                    echo_reply = f"NAV: {body.text}"
                    full_content_chunks.append(echo_reply)
                    echo_payload = json.dumps({"token": echo_reply, "done": False})
                    yield f"event: token\ndata: {echo_payload}\n\n"
            except Exception as exc:
                turn_status = TurnStatus.FAILED
                err_data = json.dumps({"error": str(exc), "done": True})
                yield f"event: error\ndata: {err_data}\n\n"
                return
            finally:
                complete_text = "".join(full_content_chunks)
                if complete_text:
                    sess.buffer.add_turn(
                        role="assistant",
                        content=complete_text,
                        turn_id=assistant_msg_id,
                    )
                    container.ledger_repo.append_turn(
                        TurnRecord(
                            turn_id=assistant_msg_id,
                            session_id=session_id,
                            role="assistant",
                            content=complete_text,
                            created_at=datetime.now(timezone.utc),
                            device_id="nav_core",
                            status=turn_status,
                        )
                    )
                    container.session_manager.touch_session(session_id)

            # Done event
            done_payload = json.dumps(
                {
                    "message_id": assistant_msg_id,
                    "session_id": session_id,
                    "content": "".join(full_content_chunks),
                    "done": True,
                }
            )
            yield f"event: done\ndata: {done_payload}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # Synchronous Mode
    reply_text = ""
    if memory_response is not None:
        reply_text = str(memory_response.data.get("reply", ""))
    elif container.ai_gateway is not None:
        ai_resp = container.ai_gateway.generate(ai_req)
        reply_text = ai_resp.content
    else:
        reply_text = f"NAV: {body.text}"

    assistant_msg_id = f"msg_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    sess.buffer.add_turn(role="assistant", content=reply_text, turn_id=assistant_msg_id)
    container.ledger_repo.append_turn(
        TurnRecord(
            turn_id=assistant_msg_id,
            session_id=session_id,
            role="assistant",
            content=reply_text,
            created_at=now,
            device_id="nav_core",
            status=TurnStatus.COMPLETED,
        )
    )
    container.session_manager.touch_session(session_id)

    return MessageResponse(
        message_id=assistant_msg_id,
        session_id=session_id,
        role="assistant",
        content=reply_text,
        created_at=now,
        device_id="nav_core",
    )


@router.get(
    "/{session_id}/messages",
    response_model=MessageListResponse,
)
async def list_messages(
    session_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> MessageListResponse:
    sess = container.session_manager.get_session(session_id)
    if sess is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found",
        )

    ledger_turns = container.ledger_repo.get_turns(session_id)
    if ledger_turns:
        messages = [
            MessageResponse(
                message_id=t.turn_id,
                session_id=session_id,
                role="user" if t.role == "user" else "assistant",
                content=t.content,
                created_at=t.created_at,
                device_id=t.device_id,
            )
            for t in ledger_turns
        ]
    else:
        messages = [
            MessageResponse(
                message_id=t.turn_id,
                session_id=session_id,
                role="user" if t.role == "user" else "assistant",
                content=t.content,
                created_at=datetime.fromisoformat(t.created_at),
                device_id=getattr(t, "device_id", None),
            )
            for t in sess.buffer.get_turns()
        ]

    return MessageListResponse(
        session_id=session_id,
        messages=messages,
        total=len(messages),
    )

