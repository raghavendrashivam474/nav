"""Session lifecycle management, hydration, and runtime session state tracking (ADR-0027)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from core.contracts.ledger import LedgerSessionRecord
from core.ledger.sqlite_ledger_repo import SQLiteLedgerRepository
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
    turns_count_override: int | None = None

    @property
    def turns_count(self) -> int:
        if self.turns_count_override is not None:
            return self.turns_count_override
        return len(self.buffer.get_turns())


class SessionManager:
    """Manages active interaction sessions, bounded prompt buffers, and durable ledger hydration."""

    def __init__(
        self,
        ledger_repo: SQLiteLedgerRepository | None = None,
        interaction_layer_factory: Callable[[], InteractionLayer] | None = None,
        buffer_max_turns: int = 20,
    ) -> None:
        self._ledger_repo = ledger_repo
        self._interaction_factory = interaction_layer_factory
        self._buffer_max_turns = buffer_max_turns
        self._sessions: dict[str, SessionState] = {}

    def create_session(
        self,
        user_id: str | None = None,
        title: str | None = None,
        interaction_layer: InteractionLayer | None = None,
        metadata: dict[str, str] | None = None,
    ) -> SessionState:
        """Create a new session, initialize buffer, and persist to durable ledger."""
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        resolved_user = user_id.strip() if user_id and user_id.strip() else "user_default"
        session_title = title.strip() if title and title.strip() else f"Session {session_id[-4:]}"
        layer = interaction_layer
        if layer is None and self._interaction_factory is not None:
            layer = self._interaction_factory()

        state = SessionState(
            session_id=session_id,
            user_id=resolved_user,
            title=session_title,
            status="active",
            created_at=now,
            last_activity_at=now,
            buffer=ConversationBuffer(max_turns=self._buffer_max_turns),
            interaction_layer=layer,
        )
        self._sessions[session_id] = state

        if self._ledger_repo is not None:
            self._ledger_repo.upsert_session(
                LedgerSessionRecord(
                    session_id=session_id,
                    user_id=resolved_user,
                    title=session_title,
                    status="active",
                    created_at=now,
                    last_activity_at=now,
                    metadata=metadata or {},
                )
            )

        return state

    def get_session(self, session_id: str) -> SessionState | None:
        """Retrieve session from active memory, or hydrate from durable ledger if unloaded."""
        if session_id in self._sessions:
            return self._sessions[session_id]

        if self._ledger_repo is not None:
            record = self._ledger_repo.get_session(session_id)
            if record is not None:
                layer = self._interaction_factory() if self._interaction_factory else None
                buf = ConversationBuffer(max_turns=self._buffer_max_turns)
                recent_turns = self._ledger_repo.get_latest_turns(
                    session_id, limit=self._buffer_max_turns
                )
                for t in recent_turns:
                    buf.add_turn(
                        role=t.role,
                        content=t.content,
                        turn_id=t.turn_id,
                        created_at=t.created_at.isoformat(),
                    )

                state = SessionState(
                    session_id=record.session_id,
                    user_id=record.user_id,
                    title=record.title,
                    status=record.status,
                    created_at=record.created_at,
                    last_activity_at=record.last_activity_at,
                    buffer=buf,
                    interaction_layer=layer,
                    turns_count_override=record.turns_count,
                )
                self._sessions[session_id] = state
                return state

        return None

    def list_sessions(self, user_id: str | None = None) -> list[SessionState]:
        """List sessions from durable ledger or memory ordered by activity."""
        if self._ledger_repo is not None:
            records = self._ledger_repo.list_sessions(user_id=user_id)
            result: list[SessionState] = []
            for r in records:
                if r.session_id in self._sessions:
                    cached = self._sessions[r.session_id]
                    cached.turns_count_override = r.turns_count
                    result.append(cached)
                else:
                    result.append(
                        SessionState(
                            session_id=r.session_id,
                            user_id=r.user_id,
                            title=r.title,
                            status=r.status,
                            created_at=r.created_at,
                            last_activity_at=r.last_activity_at,
                            turns_count_override=r.turns_count,
                        )
                    )
            return result

        filtered = [s for s in self._sessions.values() if user_id is None or s.user_id == user_id]
        return sorted(filtered, key=lambda s: s.created_at, reverse=True)

    def touch_session(self, session_id: str) -> None:
        """Update last_activity_at in memory and persistent ledger."""
        now = datetime.now(timezone.utc)
        sess = self._sessions.get(session_id)
        if sess is not None:
            sess.last_activity_at = now
        if self._ledger_repo is not None:
            self._ledger_repo.touch_session(session_id, last_activity_at=now)

    def delete_session(self, session_id: str) -> bool:
        """Delete session from active memory and durable ledger."""
        deleted_mem = False
        if session_id in self._sessions:
            del self._sessions[session_id]
            deleted_mem = True

        deleted_db = False
        if self._ledger_repo is not None:
            deleted_db = self._ledger_repo.delete_session(session_id)

        return deleted_mem or deleted_db
