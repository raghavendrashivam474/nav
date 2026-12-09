"""Verification suite for Persistent Conversation Ledger & Hydration (Epic 3, ADR-0027)."""

from __future__ import annotations

import concurrent.futures
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import create_app
from core.contracts.device import DeviceType
from core.contracts.ledger import LedgerSessionRecord, TurnRecord, TurnStatus
from core.ledger.sqlite_ledger_repo import SQLiteLedgerRepository
from runtime.application_container import ApplicationContainer
from runtime.session_manager import SessionManager


def test_ledger_repo_direct_operations(tmp_path: Path) -> None:
    """Verify core CRUD operations on SQLiteLedgerRepository."""
    db_file = tmp_path / "test_ledger.db"
    repo = SQLiteLedgerRepository(db_path=db_file)

    now = datetime.now(timezone.utc)
    sess = LedgerSessionRecord(
        session_id="sess_alpha",
        user_id="user_test",
        title="Alpha Session",
        status="active",
        created_at=now,
        last_activity_at=now,
    )
    repo.upsert_session(sess)

    # 1. Retrieve session
    fetched = repo.get_session("sess_alpha")
    assert fetched is not None
    assert fetched.session_id == "sess_alpha"
    assert fetched.title == "Alpha Session"
    assert fetched.turns_count == 0

    # 2. Append turns
    t1 = TurnRecord(
        turn_id="turn_1",
        session_id="sess_alpha",
        role="user",
        content="Hello NAV",
        created_at=now,
        device_id="dev_desktop",
        status=TurnStatus.COMPLETED,
    )
    t2 = TurnRecord(
        turn_id="turn_2",
        session_id="sess_alpha",
        role="assistant",
        content="Greetings human",
        created_at=now,
        device_id="nav_core",
        status=TurnStatus.COMPLETED,
    )
    repo.append_turn(t1)
    repo.append_turn(t2)

    assert repo.count_turns("sess_alpha") == 2
    fetched_after = repo.get_session("sess_alpha")
    assert fetched_after is not None
    assert fetched_after.turns_count == 2

    turns = repo.get_turns("sess_alpha")
    assert len(turns) == 2
    assert turns[0].content == "Hello NAV"
    assert turns[1].content == "Greetings human"

    # 3. Cascaded delete
    assert repo.delete_session("sess_alpha") is True
    assert repo.get_session("sess_alpha") is None
    assert repo.count_turns("sess_alpha") == 0


def test_ledger_concurrent_writes(tmp_path: Path) -> None:
    """Verify thread safety and WAL concurrency for simultaneous turn writes."""
    db_file = tmp_path / "concurrent_ledger.db"
    repo = SQLiteLedgerRepository(db_path=db_file)

    now = datetime.now(timezone.utc)
    repo.upsert_session(
        LedgerSessionRecord(
            session_id="sess_concurrent",
            user_id="user_test",
            title="Concurrency Test",
            status="active",
            created_at=now,
            last_activity_at=now,
        )
    )

    def write_worker(idx: int) -> None:
        t = TurnRecord(
            turn_id=f"turn_concurrent_{idx}",
            session_id="sess_concurrent",
            role="user" if idx % 2 == 0 else "assistant",
            content=f"Message payload #{idx}",
            created_at=datetime.now(timezone.utc),
            device_id="dev_worker",
            status=TurnStatus.COMPLETED,
        )
        repo.append_turn(t)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(write_worker, i) for i in range(40)]
        for f in concurrent.futures.as_completed(futures):
            f.result()

    assert repo.count_turns("sess_concurrent") == 40


def test_session_manager_hydration_after_restart(tmp_path: Path) -> None:
    """Verify bounded ConversationBuffer hydration across simulated process restarts."""
    db_file = tmp_path / "hydration_ledger.db"
    repo = SQLiteLedgerRepository(db_path=db_file)

    # Phase 1: First runtime instance creates session and populates 25 turns
    mgr1 = SessionManager(ledger_repo=repo, buffer_max_turns=10)
    sess = mgr1.create_session(user_id="user_restart", title="Restart Test")
    sess_id = sess.session_id

    for i in range(25):
        t = TurnRecord(
            turn_id=f"turn_hist_{i}",
            session_id=sess_id,
            role="user" if i % 2 == 0 else "assistant",
            content=f"History message {i}",
            created_at=datetime.now(timezone.utc),
            device_id="dev_client",
            status=TurnStatus.COMPLETED,
        )
        repo.append_turn(t)

    # Durable ledger has all 25 turns
    assert repo.count_turns(sess_id) == 25

    # Phase 2: Simulate complete server restart (new SessionManager with empty RAM)
    mgr2 = SessionManager(ledger_repo=repo, buffer_max_turns=10)
    # Cache in mgr2 is cold
    assert sess_id not in mgr2._sessions

    # Hydrate on get_session
    hydrated_sess = mgr2.get_session(sess_id)
    assert hydrated_sess is not None
    assert hydrated_sess.session_id == sess_id
    assert hydrated_sess.title == "Restart Test"
    assert hydrated_sess.turns_count == 25

    # Sliding-window buffer has bounded turns (max 10), but contains the latest ones
    buffer_turns = hydrated_sess.buffer.get_turns()
    assert len(buffer_turns) == 10
    assert buffer_turns[0].content == "History message 15"
    assert buffer_turns[-1].content == "History message 24"


def test_api_message_persistence_and_provenance(tmp_path: Path) -> None:
    """Verify end-to-end API message roundtrip persists to ledger with client device ID."""
    memory_db = tmp_path / "api_mem.db"
    context_db = tmp_path / "api_ctx.db"
    device_db = tmp_path / "api_dev.db"
    ledger_db = tmp_path / "api_led.db"

    container = ApplicationContainer(
        db_path=memory_db,
        context_db_path=context_db,
        device_db_path=device_db,
        ledger_db_path=ledger_db,
        init_ai=False,
    )

    # Register a paired client device
    challenge = container.device_service.create_pairing_challenge("user_alice")
    device_rec, alice_token = container.device_service.claim_pairing_challenge(
        challenge_code=challenge.challenge_code,
        device_name="Alice MacBook Pro",
        device_type=DeviceType.DESKTOP,
    )
    device_id = device_rec.device_id

    app = create_app(container=container)
    client = TestClient(app)
    auth_headers = {"Authorization": f"Bearer {alice_token}"}

    # 1. Alice creates session
    s_resp = client.post(
        "/api/v1/sessions",
        json={"title": "Alice Engineering Log"},
        headers=auth_headers,
    )
    assert s_resp.status_code == 201
    sess_id = s_resp.json()["session_id"]

    # 2. Alice sends a message
    msg_resp = client.post(
        f"/api/v1/sessions/{sess_id}/messages",
        json={"text": "Initialize reactor calibration", "stream": False},
        headers=auth_headers,
    )
    assert msg_resp.status_code == 200

    # 3. Verify ledger entries
    ledger_turns = container.ledger_repo.get_turns(sess_id)
    assert len(ledger_turns) == 2
    # User turn has Alice's device_id
    assert ledger_turns[0].role == "user"
    assert ledger_turns[0].content == "Initialize reactor calibration"
    assert ledger_turns[0].device_id == device_id
    # Assistant turn has core device_id
    assert ledger_turns[1].role == "assistant"
    assert ledger_turns[1].device_id == "nav_core"

    # 4. Simulate container restart with the same databases
    container2 = ApplicationContainer(
        db_path=memory_db,
        context_db_path=context_db,
        device_db_path=device_db,
        ledger_db_path=ledger_db,
        init_ai=False,
    )
    app2 = create_app(container=container2)
    client2 = TestClient(app2)

    # Alice queries history on new instance
    hist_resp = client2.get(f"/api/v1/sessions/{sess_id}/messages", headers=auth_headers)
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert hist_data["total"] == 2
    assert hist_data["messages"][0]["content"] == "Initialize reactor calibration"
