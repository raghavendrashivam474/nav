"""Session management endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_container
from api.middleware.authentication import get_current_user_token
from api.schemas.session import CreateSessionRequest, SessionListResponse, SessionResponse
from runtime.application_container import ApplicationContainer

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post(
    "",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_current_user_token)],
)
async def create_session(
    body: CreateSessionRequest | None = None,
    container: ApplicationContainer = Depends(get_container),
) -> SessionResponse:
    title = body.title if body else None
    user_id = body.user_id if body else None
    interaction = container.create_interaction_layer_for_session()
    sess = container.session_manager.create_session(
        user_id=user_id,
        title=title,
        interaction_layer=interaction,
    )
    return SessionResponse(
        session_id=sess.session_id,
        user_id=sess.user_id,
        title=sess.title,
        status=sess.status,
        created_at=sess.created_at,
        last_activity_at=sess.last_activity_at,
        turns_count=sess.turns_count,
    )


@router.get(
    "",
    response_model=SessionListResponse,
    dependencies=[Depends(get_current_user_token)],
)
async def list_sessions(
    container: ApplicationContainer = Depends(get_container),
) -> SessionListResponse:
    sessions = container.session_manager.list_sessions()
    items = [
        SessionResponse(
            session_id=s.session_id,
            user_id=s.user_id,
            title=s.title,
            status=s.status,
            created_at=s.created_at,
            last_activity_at=s.last_activity_at,
            turns_count=s.turns_count,
        )
        for s in sessions
    ]
    return SessionListResponse(sessions=items)


@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    dependencies=[Depends(get_current_user_token)],
)
async def get_session(
    session_id: str,
    container: ApplicationContainer = Depends(get_container),
) -> SessionResponse:
    sess = container.session_manager.get_session(session_id)
    if sess is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found",
        )
    return SessionResponse(
        session_id=sess.session_id,
        user_id=sess.user_id,
        title=sess.title,
        status=sess.status,
        created_at=sess.created_at,
        last_activity_at=sess.last_activity_at,
        turns_count=sess.turns_count,
    )


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_current_user_token)],
)
async def delete_session(
    session_id: str,
    container: ApplicationContainer = Depends(get_container),
) -> None:
    deleted = container.session_manager.delete_session(session_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found",
        )
