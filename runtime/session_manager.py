"""Session lifecycle management and runtime session state tracking."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from interfaces.interaction.interaction_layer import InteractionLayer
from runtime.conversation_buffer import ConversationBuffer


@dataclass
class SessionState:
    session_id: str
    user_id: str
    title: str
    status: str
    created_at: datetime
    last_activity_at: datetime
    buffer: ConversationBuffer = field(default_factory=ConversationBuffer)
    interaction_layer: InteractionLayer | None = None

    @property
    def turns_count(self) -> int:
        return len(self.buffer.get_turns())


class SessionManager:
    """Manages active interaction sessions, their conversation buffers, and lifecycle."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}

    def create_session(
        self,
        user_id: str | None = None,
        title: str | None = None,
        interaction_layer: InteractionLayer | None = None,
    ) -> SessionState:
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        resolved_user = user_id.strip() if user_id and user_id.strip() else "user_default"
        session_title = title.strip() if title and title.strip() else f"Session {session_id[-4:]}"

        state = SessionState(
            session_id=session_id,
            user_id=resolved_user,
            title=session_title,
            status="active",
            created_at=now,
            last_activity_at=now,
            buffer=ConversationBuffer(),
            interaction_layer=interaction_layer,
        )
        self._sessions[session_id] = state
        return state

    def get_session(self, session_id: str) -> SessionState | None:
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[SessionState]:
        return sorted(self._sessions.values(), key=lambda s: s.created_at, reverse=True)

    def touch_session(self, session_id: str) -> None:
        sess = self._sessions.get(session_id)
        if sess is not None:
            sess.last_activity_at = datetime.now(timezone.utc)

    def delete_session(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False
