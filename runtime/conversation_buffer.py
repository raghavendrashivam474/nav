"""Conversation history buffer with sliding-window truncation and token budgeting."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class ChatTurn:
    turn_id: str
    role: str
    content: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ConversationBuffer:
    """Sliding-window multi-turn conversation buffer.

    Maintains recent turns within bounded turn and token budgets.
    Approximate token counting defaults to 4 characters per token.
    """

    def __init__(self, max_turns: int = 20, max_tokens: int = 4096) -> None:
        if max_turns < 1:
            raise ValueError("max_turns must be at least 1")
        if max_tokens < 1:
            raise ValueError("max_tokens must be at least 1")
        self._max_turns = max_turns
        self._max_tokens = max_tokens
        self._turns: list[ChatTurn] = []

    @property
    def max_turns(self) -> int:
        return self._max_turns

    @property
    def max_tokens(self) -> int:
        return self._max_tokens

    def add_turn(
        self,
        role: str,
        content: str,
        turn_id: str | None = None,
        created_at: str | None = None,
    ) -> ChatTurn:
        """Add a turn and apply sliding-window constraints."""
        turn = ChatTurn(
            turn_id=turn_id or str(uuid.uuid4()),
            role=role,
            content=content,
            created_at=created_at or datetime.now(timezone.utc).isoformat(),
        )
        self._turns.append(turn)
        self._prune()
        return turn

    def get_turns(self) -> list[ChatTurn]:
        """Return the current list of turns."""
        return list(self._turns)

    def clear(self) -> None:
        """Clear all conversation history."""
        self._turns.clear()

    def estimate_tokens(self) -> int:
        """Estimate token count across all turns (approx 4 chars/token)."""
        total_chars = sum(len(t.content) + len(t.role) for t in self._turns)
        return max(1, total_chars // 4) if self._turns else 0

    def _prune(self) -> None:
        """Ensure turn count and token count do not exceed limits."""
        if len(self._turns) > self._max_turns:
            self._turns = self._turns[-self._max_turns :]
        while len(self._turns) > 1 and self.estimate_tokens() > self._max_tokens:
            self._turns.pop(0)
