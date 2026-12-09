"""Contracts for the persistent conversation ledger (ADR-0027)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TurnStatus(str, Enum):
    COMPLETED = "completed"
    STREAMING = "streaming"
    INTERRUPTED = "interrupted"
    FAILED = "failed"


@dataclass(frozen=True)
class TurnRecord:
    """Authoritative durable record of a single conversation turn."""

    turn_id: str
    session_id: str
    role: str
    content: str
    created_at: datetime
    device_id: str | None = None
    status: TurnStatus = TurnStatus.COMPLETED
    token_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LedgerSessionRecord:
    """Authoritative durable record of a conversation session."""

    session_id: str
    user_id: str
    title: str
    status: str
    created_at: datetime
    last_activity_at: datetime
    turns_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
