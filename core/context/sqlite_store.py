"""SQLite-backed ContextStore implementation.

Provides persistent storage for UserContext, SessionContext, ConversationContext,
and PersonalContext (Projects, Goals, Commitments, CurrentFocus) across restarts.
Uses only the Python standard library sqlite3 module.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import Any

from core.contracts.context import (
    Commitment,
    ConversationContext,
    CurrentFocus,
    Goal,
    PersonalContext,
    Project,
    SessionContext,
    UserContext,
)
from core.log import get_logger

logger = get_logger(__name__)


class SQLiteContextStore:
    """Persistent SQLite context repository with idempotent schema initialization."""

    def __init__(self, db_path: str | Path = "data/nav_context.db") -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        """Create tables and indices idempotently."""
        with self._get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    preferences_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    turns_count INTEGER NOT NULL DEFAULT 0,
                    history_summary TEXT
                );

                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    description TEXT NOT NULL DEFAULT '',
                    priority INTEGER NOT NULL DEFAULT 0,
                    current_focus TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);

                CREATE TABLE IF NOT EXISTS goals (
                    goal_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    priority INTEGER NOT NULL DEFAULT 0,
                    project_id TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_goals_user ON goals(user_id);

                CREATE TABLE IF NOT EXISTS commitments (
                    commitment_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                );
                CREATE INDEX IF NOT EXISTS idx_commitments_user ON commitments(user_id);

                CREATE TABLE IF NOT EXISTS current_focus (
                    user_id TEXT PRIMARY KEY,
                    project_id TEXT,
                    goal_id TEXT,
                    activity TEXT NOT NULL DEFAULT '',
                    topic TEXT NOT NULL DEFAULT ''
                );
                """
            )
            conn.commit()

    # --- User -----------------------------------------------------------

    def get_user(self, user_id: str) -> UserContext:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT preferences_json FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                return UserContext(user_id=user_id)
            prefs = json.loads(row["preferences_json"])
            return UserContext(user_id=user_id, preferences=prefs)

    def update_user(self, user_id: str, **preferences: Any) -> UserContext:
        current = self.get_user(user_id)
        merged = {**current.preferences, **preferences}
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, preferences_json)
                VALUES (?, ?)
                ON CONFLICT(user_id) DO UPDATE SET preferences_json = excluded.preferences_json
                """,
                (user_id, json.dumps(merged)),
            )
            conn.commit()
        return UserContext(user_id=user_id, preferences=merged)

    # --- Session --------------------------------------------------------

    def get_session(self, session_id: str) -> SessionContext:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT metadata_json FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return SessionContext(session_id=session_id)
            meta = json.loads(row["metadata_json"])
            return SessionContext(session_id=session_id, metadata=meta)

    def update_session(self, session_id: str, **metadata: Any) -> SessionContext:
        current = self.get_session(session_id)
        merged = {**current.metadata, **metadata}
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, metadata_json)
                VALUES (?, ?)
                ON CONFLICT(session_id) DO UPDATE SET metadata_json = excluded.metadata_json
                """,
                (session_id, json.dumps(merged)),
            )
            conn.commit()
        return SessionContext(session_id=session_id, metadata=merged)

    # --- Conversation ---------------------------------------------------

    def get_conversation(self, conversation_id: str) -> ConversationContext:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT turns_count, history_summary FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None:
                return ConversationContext(conversation_id=conversation_id)
            return ConversationContext(
                conversation_id=conversation_id,
                turns_count=row["turns_count"],
                history_summary=row["history_summary"],
            )

    def update_conversation(
        self,
        conversation_id: str,
        turns_increment: int = 1,
        history_summary: str | None = None,
    ) -> ConversationContext:
        current = self.get_conversation(conversation_id)
        new_turns = current.turns_count + turns_increment
        new_summary = history_summary or current.history_summary
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO conversations (conversation_id, turns_count, history_summary)
                VALUES (?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    turns_count = excluded.turns_count,
                    history_summary = excluded.history_summary
                """,
                (conversation_id, new_turns, new_summary),
            )
            conn.commit()
        return ConversationContext(
            conversation_id=conversation_id,
            turns_count=new_turns,
            history_summary=new_summary,
        )

    # --- Personal Context -----------------------------------------------

    def get_personal(self, user_id: str) -> PersonalContext:
        with self._get_connection() as conn:
            # Projects
            proj_rows = conn.execute(
                "SELECT * FROM projects WHERE user_id = ?", (user_id,)
            ).fetchall()
            projects = tuple(
                Project(
                    project_id=r["project_id"],
                    name=r["name"],
                    status=r["status"],
                    description=r["description"],
                    priority=r["priority"],
                    current_focus=r["current_focus"],
                )
                for r in proj_rows
            )

            # Goals
            goal_rows = conn.execute(
                "SELECT * FROM goals WHERE user_id = ?", (user_id,)
            ).fetchall()
            goals = tuple(
                Goal(
                    goal_id=r["goal_id"],
                    description=r["description"],
                    status=r["status"],
                    priority=r["priority"],
                    project_id=r["project_id"],
                )
                for r in goal_rows
            )

            # Commitments
            comm_rows = conn.execute(
                "SELECT * FROM commitments WHERE user_id = ?", (user_id,)
            ).fetchall()
            commitments = tuple(
                Commitment(
                    commitment_id=r["commitment_id"],
                    description=r["description"],
                    status=r["status"],
                )
                for r in comm_rows
            )

            # Focus
            focus_row = conn.execute(
                "SELECT * FROM current_focus WHERE user_id = ?", (user_id,)
            ).fetchone()
            focus = None
            if focus_row is not None:
                focus = CurrentFocus(
                    project_id=focus_row["project_id"],
                    goal_id=focus_row["goal_id"],
                    activity=focus_row["activity"],
                    topic=focus_row["topic"],
                )

            return PersonalContext(
                projects=projects,
                goals=goals,
                commitments=commitments,
                current_focus=focus,
            )

    def set_personal(self, user_id: str, personal: PersonalContext) -> PersonalContext:
        with self._get_connection() as conn:
            # Replace projects
            conn.execute("DELETE FROM projects WHERE user_id = ?", (user_id,))
            for p in personal.projects:
                conn.execute(
                    """
                    INSERT INTO projects (
                        project_id, user_id, name, status, description, priority, current_focus
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p.project_id,
                        user_id,
                        p.name,
                        p.status,
                        p.description,
                        p.priority,
                        p.current_focus,
                    ),
                )

            # Replace goals
            conn.execute("DELETE FROM goals WHERE user_id = ?", (user_id,))
            for g in personal.goals:
                conn.execute(
                    """
                    INSERT INTO goals (goal_id, user_id, description, status, priority, project_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (g.goal_id, user_id, g.description, g.status, g.priority, g.project_id),
                )

            # Replace commitments
            conn.execute("DELETE FROM commitments WHERE user_id = ?", (user_id,))
            for c in personal.commitments:
                conn.execute(
                    """
                    INSERT INTO commitments (commitment_id, user_id, description, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (c.commitment_id, user_id, c.description, c.status),
                )

            # Replace focus
            conn.execute("DELETE FROM current_focus WHERE user_id = ?", (user_id,))
            if personal.current_focus is not None:
                conn.execute(
                    """
                    INSERT INTO current_focus (user_id, project_id, goal_id, activity, topic)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        personal.current_focus.project_id,
                        personal.current_focus.goal_id,
                        personal.current_focus.activity,
                        personal.current_focus.topic,
                    ),
                )
            conn.commit()
        return personal

    def add_project(self, user_id: str, project: Project) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(p for p in pc.projects if p.project_id != project.project_id)
        return self.set_personal(user_id, replace(pc, projects=filtered + (project,)))

    def remove_project(self, user_id: str, project_id: str) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(p for p in pc.projects if p.project_id != project_id)
        return self.set_personal(user_id, replace(pc, projects=filtered))

    def add_goal(self, user_id: str, goal: Goal) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(g for g in pc.goals if g.goal_id != goal.goal_id)
        return self.set_personal(user_id, replace(pc, goals=filtered + (goal,)))

    def remove_goal(self, user_id: str, goal_id: str) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(g for g in pc.goals if g.goal_id != goal_id)
        return self.set_personal(user_id, replace(pc, goals=filtered))

    def add_commitment(self, user_id: str, commitment: Commitment) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(c for c in pc.commitments if c.commitment_id != commitment.commitment_id)
        return self.set_personal(user_id, replace(pc, commitments=filtered + (commitment,)))

    def remove_commitment(self, user_id: str, commitment_id: str) -> PersonalContext:
        pc = self.get_personal(user_id)
        filtered = tuple(c for c in pc.commitments if c.commitment_id != commitment_id)
        return self.set_personal(user_id, replace(pc, commitments=filtered))

    def set_focus(self, user_id: str, focus: CurrentFocus | None) -> PersonalContext:
        pc = self.get_personal(user_id)
        return self.set_personal(user_id, replace(pc, current_focus=focus))
