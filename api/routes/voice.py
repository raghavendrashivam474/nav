"""Voice API endpoints: transcription, synthesis, and full-turn voice interaction."""

from __future__ import annotations

import base64
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_container
from api.middleware.authentication import get_current_principal
from api.schemas.voice import (
    VoiceInteractRequest,
    VoiceInteractResponse,
    VoiceSynthesizeRequest,
    VoiceSynthesizeResponse,
    VoiceTranscribeRequest,
    VoiceTranscribeResponse,
)
from capabilities.research.intent import (
    ResearchIntentEvaluator,
    ResearchIntentOutcome,
    format_research_response,
)
from core.contracts.ai import AIMessage, AIRequest
from core.contracts.capability import Request
from core.contracts.device import AuthenticatedPrincipal
from core.contracts.ledger import TurnRecord, TurnStatus
from core.contracts.security import ActorIdentity, ActorType
from interfaces.voice.audio import AudioInput
from interfaces.voice.errors import STTError, TTSError
from runtime.application_container import ApplicationContainer

router = APIRouter(prefix="/voice", tags=["voice"])

_intent_evaluator = ResearchIntentEvaluator()


def _build_actor_identity(principal: AuthenticatedPrincipal) -> ActorIdentity:
    return ActorIdentity(
        actor_id=principal.user_id,
        actor_type=ActorType.USER,
        trust_level=1,
        metadata={"device_id": principal.device_id},
    )


@router.post(
    "/transcribe",
    response_model=VoiceTranscribeResponse,
    status_code=status.HTTP_200_OK,
)
async def transcribe_audio(
    body: VoiceTranscribeRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> VoiceTranscribeResponse:
    """Transcribe raw audio into text using the configured STT provider."""
    try:
        raw_bytes = base64.b64decode(body.audio_base64)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid base64 audio payload: {exc}",
        ) from exc

    audio_in = AudioInput(
        samples=raw_bytes,
        sample_rate=body.sample_rate,
        channels=body.channels,
    )
    try:
        stt = container.stt_provider
        transcript = stt.transcribe(audio_in)
        return VoiceTranscribeResponse(
            text=transcript,
            transcript=transcript,
            provider=stt.name,
            duration_seconds=audio_in.duration_seconds,
        )
    except STTError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Speech transcription failed: {exc}",
        ) from exc


@router.post(
    "/synthesize",
    response_model=VoiceSynthesizeResponse,
    status_code=status.HTTP_200_OK,
)
async def synthesize_speech(
    body: VoiceSynthesizeRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> VoiceSynthesizeResponse:
    """Synthesize text into speech using the configured TTS provider."""
    try:
        tts = container.tts_provider
        audio_out = tts.synthesize(body.text)
        audio_b64 = None
        if isinstance(audio_out.samples, bytes):
            audio_b64 = base64.b64encode(audio_out.samples).decode("ascii")
        elif isinstance(audio_out.samples, (list, tuple)):
            audio_b64 = base64.b64encode(bytes(audio_out.samples)).decode("ascii")

        return VoiceSynthesizeResponse(
            audio_base64=audio_b64,
            sample_rate=audio_out.sample_rate,
            channels=audio_out.channels,
            provider=tts.name,
            metadata=audio_out.metadata,
        )
    except TTSError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Speech synthesis failed: {exc}",
        ) from exc


@router.post(
    "/interact",
    response_model=VoiceInteractResponse,
    status_code=status.HTTP_200_OK,
)
async def voice_interaction(
    body: VoiceInteractRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    container: ApplicationContainer = Depends(get_container),
) -> VoiceInteractResponse:
    """Push-to-talk turn: transcribes audio, processes turn, and synthesizes reply."""
    # 1. Resolve or create session
    session_id = body.session_id
    if session_id:
        sess = container.session_manager.get_session(session_id)
        if sess is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session '{session_id}' not found",
            )
    else:
        sess = container.session_manager.create_session(user_id=principal.user_id)
        session_id = sess.session_id

    # 2. Transcribe incoming audio
    try:
        raw_bytes = base64.b64decode(body.audio_base64)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid base64 audio payload: {exc}",
        ) from exc

    audio_in = AudioInput(
        samples=raw_bytes,
        sample_rate=body.sample_rate,
        channels=body.channels,
    )
    try:
        transcript = container.stt_provider.transcribe(audio_in)
    except STTError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Speech transcription failed: {exc}",
        ) from exc

    if not transcript.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transcribed audio yielded empty utterance",
        )

    # 3. Enrich context and record user turn
    container.context_manager.update_conversation_context(conversation_id=session_id)
    user_turn = sess.buffer.add_turn(role="user", content=transcript)
    user_turn_time = datetime.fromisoformat(user_turn.created_at)
    container.ledger_repo.append_turn(
        TurnRecord(
            turn_id=user_turn.turn_id,
            session_id=session_id,
            role="user",
            content=transcript,
            created_at=user_turn_time,
            device_id=principal.device_id,
            status=TurnStatus.COMPLETED,
        )
    )

    # 4. Evaluate research intent
    active_research_ctx = None
    if hasattr(container.context_manager, "get_session_context"):
        sess_ctx = container.context_manager.get_session_context(session_id)
        if sess_ctx is not None:
            active_research_ctx = sess_ctx.research

    research_available = container.orchestrator is not None and container.orchestrator.registry.has(
        "research"
    )
    intent_assessment = _intent_evaluator.assess(
        prompt=transcript,
        active_research_context=active_research_ctx,
        research_available=research_available,
    )

    reply_text = ""
    actor = _build_actor_identity(principal)

    if intent_assessment.outcome == ResearchIntentOutcome.CLARIFICATION_REQUIRED:
        reply_text = (
            "What specific question or topic would you like me to research? "
            "Please provide a few details so I can find the most relevant sources."
        )
    elif intent_assessment.outcome == ResearchIntentOutcome.UNAVAILABLE:
        reply_text = (
            "I'm sorry, external research capability is currently unavailable. "
            "I can still answer questions based on my built-in knowledge."
        )
    elif intent_assessment.outcome == ResearchIntentOutcome.RESEARCH:
        req = Request(
            request_id=f"req_{uuid.uuid4().hex[:12]}",
            payload={
                "action": "invoke",
                "question": intent_assessment.cleaned_question,
                "session_id": session_id,
                "user_id": sess.user_id,
                "save_to_memory": intent_assessment.save_to_memory,
                "continuation_intent": intent_assessment.continuation_intent.value,
                "_actor": actor,
            },
        )
        resp = container.orchestrator.route_request("research", req)
        if not resp.success:
            reply_text = f"Research could not be completed: {resp.error or 'Unknown error'}"
        else:
            reply_text = format_research_response(resp.data)
    else:
        # Standard Cognition / AI Gateway path
        enriched_prompt = container.cognition_capability.enrich_prompt_with_context(
            prompt=transcript,
            user_id=sess.user_id,
            session_id=session_id,
        )
        if container.ai_gateway is not None:
            history_turns = sess.buffer.get_turns()
            ai_messages: list[AIMessage] = []
            for h in history_turns[:-1]:
                ai_messages.append(AIMessage(role=h.role, content=h.content))
            ai_messages.append(AIMessage(role="user", content=enriched_prompt))
            ai_req = AIRequest(messages=ai_messages)
            ai_resp = container.ai_gateway.generate(ai_req)
            reply_text = ai_resp.content or ""
        else:
            reply_text = f"Voice response to: {transcript}"

    # 5. Record assistant turn in buffer and durable ledger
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

    # 6. Synthesize speech if requested
    synth_resp: VoiceSynthesizeResponse | None = None
    synth_audio_b64: str | None = None
    should_synth = body.synthesize_response and body.synthesize_reply
    if should_synth:
        try:
            tts = container.tts_provider
            audio_out = tts.synthesize(reply_text)
            if isinstance(audio_out.samples, bytes):
                synth_audio_b64 = base64.b64encode(audio_out.samples).decode("ascii")
            elif isinstance(audio_out.samples, (list, tuple)):
                synth_audio_b64 = base64.b64encode(bytes(audio_out.samples)).decode("ascii")

            synth_resp = VoiceSynthesizeResponse(
                audio_base64=synth_audio_b64,
                sample_rate=audio_out.sample_rate,
                channels=audio_out.channels,
                provider=tts.name,
                metadata=audio_out.metadata,
            )
        except TTSError:
            synth_resp = None
            synth_audio_b64 = None

    return VoiceInteractResponse(
        session_id=session_id,
        transcript=transcript,
        user_transcript=transcript,
        response_text=reply_text,
        assistant_reply=reply_text,
        assistant_turn_id=assistant_msg_id,
        audio_base64=synth_audio_b64,
        synthesized_audio=synth_resp,
    )
