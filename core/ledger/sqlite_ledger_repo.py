"""SQLite repository for durable conversation ledger persistence (ADR-0027)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.contracts.ledger import LedgerSessionRecord, TurnRecord, TurnStatus


class SQLiteLedgerRepository:
    """Thread-safe SQLite repository for conversation sessions and immutable turn history."""

    def __init__(self, db_path: str | Path = "data/nav_ledger.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _get_connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self._db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create tables and indices idempotently."""
        with self._get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS ledger_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    last_activity_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_ledger_sessions_user
                    ON ledger_sessions(user_id);
                CREATE INDEX IF NOT EXISTS idx_ledger_sessions_activity
                    ON ledger_sessions(last_activity_at DESC);

                CREATE TABLE IF NOT EXISTS ledger_turns (
                    turn_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES ledger_sessions(session_id)
                        ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    device_id TEXT,
                    status TEXT NOT NULL DEFAULT 'completed',
                    token_count INTEGER,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_ledger_turns_session_time
                    ON ledger_turns(session_id, created_at ASC);
                CREATE INDEX IF NOT EXISTS idx_ledger_turns_device
                    ON ledger_turns(device_id);
                """
            )

    def upsert_session(self, session: LedgerSessionRecord) -> None:
        """Insert or update a conversation session record."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO ledger_sessions (
                    session_id, user_id, title, status, created_at,
                    last_activity_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    title=excluded.title,
                    status=excluded.status,
                    last_activity_at=excluded.last_activity_at,
                    metadata_json=excluded.metadata_json;
                """,
                (
                    session.session_id,
                    session.user_id,
                    session.title,
                    session.status,
                    session.created_at.isoformat(),
                    session.last_activity_at.isoformat(),
                    json.dumps(session.metadata),
                ),
            )

    def get_session(self, session_id: str) -> LedgerSessionRecord | None:
        """Retrieve a session record by ID, including its turns count."""
        with self._get_connection() as conn:
            row = conn.execute(
                """
                SELECT s.session_id, s.user_id, s.title, s.status, s.created_at,
                       s.last_activity_at, s.metadata_json, COUNT(t.turn_id) AS turns_count
                FROM ledger_sessions s
                LEFT JOIN ledger_turns t ON s.session_id = t.session_id
                WHERE s.session_id = ?
                GROUP BY s.session_id;
                """,
                (session_id,),
            ).fetchone()

            if not row:
                return None

            return self._row_to_session(row)

    def list_sessions(
        self, user_id: str | None = None, limit: int = 100
    ) -> list[LedgerSessionRecord]:
        """List sessions ordered by most recent activity."""
        query = """
            SELECT s.session_id, s.user_id, s.title, s.status, s.created_at,
                   s.last_activity_at, s.metadata_json, COUNT(t.turn_id) AS turns_count
            FROM ledger_sessions s
            LEFT JOIN ledger_turns t ON s.session_id = t.session_id
        """
        params: list[Any] = []
        if user_id:
            query += " WHERE s.user_id = ?"
            params.append(user_id)

        query += " GROUP BY s.session_id ORDER BY s.last_activity_at DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_session(r) for r in rows]

    def touch_session(self, session_id: str, last_activity_at: datetime | None = None) -> None:
        """Update last_activity_at for a session."""
        ts = (last_activity_at or datetime.now(timezone.utc)).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE ledger_sessions SET last_activity_at = ? WHERE session_id = ?",
                (ts, session_id),
            )

    def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its associated turns."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM ledger_sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    def append_turn(self, turn: TurnRecord) -> None:
        """Append an authoritative turn to the durable ledger."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO ledger_turns (
                    turn_id, session_id, role, content, created_at,
                    device_id, status, token_count, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(turn_id) DO UPDATE SET
                    content=excluded.content,
                    status=excluded.status,
                    token_count=excluded.token_count,
                    metadata_json=excluded.metadata_json;
                """,
                (
                    turn.turn_id,
                    turn.session_id,
                    turn.role,
                    turn.content,
                    turn.created_at.isoformat(),
                    turn.device_id,
                    turn.status.value,
                    turn.token_count,
                    json.dumps(turn.metadata),
                ),
            )
            # Update parent session activity timestamp
            conn.execute(
                "UPDATE ledger_sessions SET last_activity_at = ? WHERE session_id = ?",
                (turn.created_at.isoformat(), turn.session_id),
            )

    def update_turn_content(
        self,
        turn_id: str,
        content: str,
        status: TurnStatus = TurnStatus.COMPLETED,
        token_count: int | None = None,
    ) -> None:
        """Update turn content and status after streaming or completion."""
        with self._get_connection() as conn:
            conn.execute(
                """
                UPDATE ledger_turns
                SET content = ?, status = ?, token_count = COALESCE(?, token_count)
                WHERE turn_id = ?
                """,
                (content, status.value, token_count, turn_id),
            )

    def get_turns(
        self,
        session_id: str,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[TurnRecord]:
        """Fetch conversation turns ordered chronologically."""
        query = """
            SELECT turn_id, session_id, role, content, created_at,
                   device_id, status, token_count, metadata_json
            FROM ledger_turns
            WHERE session_id = ?
            ORDER BY created_at ASC
        """
        params: list[Any] = [session_id]
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_turn(r) for r in rows]

    def get_latest_turns(self, session_id: str, limit: int = 20) -> list[TurnRecord]:
        """Fetch the most recent turns for buffer hydration in chronological order."""
        query = """
            SELECT turn_id, session_id, role, content, created_at,
                   device_id, status, token_count, metadata_json
            FROM (
                SELECT turn_id, session_id, role, content, created_at,
                       device_id, status, token_count, metadata_json
                FROM ledger_turns
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ) sub
            ORDER BY created_at ASC;
        """
        with self._get_connection() as conn:
            rows = conn.execute(query, (session_id, limit)).fetchall()
            return [self._row_to_turn(r) for r in rows]

    def count_turns(self, session_id: str) -> int:
        """Count total turns recorded for a session."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM ledger_turns WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            return int(row["c"]) if row else 0

    @staticmethod
    def _row_to_session(row: sqlite3.Row) -> LedgerSessionRecord:
        raw_meta = row["metadata_json"]
        meta = json.loads(raw_meta) if raw_meta else {}
        return LedgerSessionRecord(
            session_id=row["session_id"],
            user_id=row["user_id"],
            title=row["title"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            last_activity_at=datetime.fromisoformat(row["last_activity_at"]),
            turns_count=int(row["turns_count"]),
            metadata=meta,
        )

    @staticmethod
    def _row_to_turn(row: sqlite3.Row) -> TurnRecord:
        raw_meta = row["metadata_json"]
        meta = json.loads(raw_meta) if raw_meta else {}
        return TurnRecord(
            turn_id=row["turn_id"],
            session_id=row["session_id"],
            role=row["role"],
            content=row["content"],
            created_at=datetime.fromisoformat(row["created_at"]),
            device_id=row["device_id"],
            status=TurnStatus(row["status"]),
            token_count=row["token_count"],
            metadata=meta,
        )
