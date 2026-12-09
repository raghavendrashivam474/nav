"""Unit tests for SQLiteContextStore persistence and user isolation."""
from pathlib import Path

import pytest

from core.context.sqlite_store import SQLiteContextStore
from core.contracts.context import Commitment, CurrentFocus, Goal, Project


@pytest.fixture
def store(tmp_path: Path) -> SQLiteContextStore:
    db = tmp_path / "test_context.db"
    return SQLiteContextStore(db_path=db)


def test_user_context_persistence(tmp_path: Path) -> None:
    db = tmp_path / "test_user_ctx.db"
    store1 = SQLiteContextStore(db_path=db)
    store1.update_user("user_1", theme="dark", model_preference="mistral")

    store2 = SQLiteContextStore(db_path=db)
    u1 = store2.get_user("user_1")
    assert u1.preferences["theme"] == "dark"
    assert u1.preferences["model_preference"] == "mistral"

    # User isolation
    u2 = store2.get_user("user_2")
    assert u2.preferences == {}


def test_personal_context_projects_and_goals(store: SQLiteContextStore) -> None:
    store.add_project(
        "user_1",
        Project(project_id="proj_1", name="Project Alpha", description="Core mission"),
    )
    store.add_goal(
        "user_1",
        Goal(goal_id="goal_1", description="Deliver manifestation build", priority=1),
    )
    store.add_commitment(
        "user_1",
        Commitment(commitment_id="comm_1", description="Maintain deterministic security"),
    )
    store.set_focus(
        "user_1",
        CurrentFocus(topic="Architecture", activity="Coding S-NIM-01"),
    )

    pc = store.get_personal("user_1")
    assert len(pc.projects) == 1
    assert pc.projects[0].name == "Project Alpha"
    assert len(pc.goals) == 1
    assert pc.goals[0].description == "Deliver manifestation build"
    assert len(pc.commitments) == 1
    assert pc.current_focus is not None
    assert pc.current_focus.topic == "Architecture"

    # Verify user isolation
    pc2 = store.get_personal("user_2")
    assert len(pc2.projects) == 0
    assert len(pc2.goals) == 0
    assert pc2.current_focus is None
