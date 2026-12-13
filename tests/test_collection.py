from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from satori import collection as jobs
from satori.api import app
from satori.schedule import next_slot

client = TestClient(app)
url = "/api/v1/collection"
weekly = dict(cadence="weekly", weekday=0, clock="22:40")
success = {"status": "completed", "applied": 2, "unchanged": 4}


def test_japan_schedule(database):
    state = client.get(url).json()
    assert state["settings"] == weekly
    assert state["status"] == "idle"
    now = datetime(2026, 12, 14, 13, 40, tzinfo=UTC)
    assert next_slot(jobs.Settings(**weekly), now) == now + timedelta(weeks=1)
    assert next_slot(
        jobs.Settings(cadence="daily", weekday=0, clock="00:01"), now
    ) == now.replace(hour=15, minute=1)
    for invalid in [dict(clock="24:00"), dict(weekday=7), dict(cadence="hourly")]:
        assert client.put(url, json=weekly | invalid).status_code == 422
    assert client.put(url, json=weekly | dict(weekday=4, clock="14:15")).is_success
    slot = jobs.current()["next_run"].astimezone(UTC)
    assert (slot.weekday(), slot.hour, slot.minute) == (4, 5, 15)


def test_manual_while_paused_and_duplicate_submissions(database):
    client.put(url, json=weekly | dict(cadence="manual"))
    assert jobs.current()["next_run"] is None
    assert not jobs.run_due(database, lambda _: pytest.fail())
    assert client.post(url + "/run", json={"batch": 0}).json()["queued"]
    assert not client.post(url + "/run", json={"batch": 0}).json()["queued"]
    with database.connect() as conn:
        assert conn.scalar(sa.select(jobs.pending()))

    def collect(engine):
        assert jobs.current()["status"] == "running"
        assert not jobs.run_due(engine, lambda _: pytest.fail())
        assert not jobs.enqueue(jobs.Request(batch=1))["queued"]
        return [success, dict(status="failed", applied=0, unchanged=0)]

    assert jobs.run_due(database, collect)
    state = jobs.current()
    assert state["trigger"] == "manual" and state["status"] == "partial"
    assert state["result"] == dict(total=2, issues=1, applied=2, unchanged=4)
    assert not jobs.enqueue(jobs.Request(batch=0))["queued"]
    assert not jobs.run_due(database, collect)


def test_due_once_and_schedule_edit_during_collection(database):
    with database.begin() as conn:
        conn.execute(
            jobs.schedule.update().values(next_run=sa.func.now() - timedelta(days=12))
        )
    assert jobs.run_due(database, lambda _: [success])
    state = jobs.current()
    assert state["trigger"] == "scheduled" and state["status"] == "completed"
    assert state["next_run"] > datetime.now(UTC)
    assert not jobs.run_due(database, lambda _: pytest.fail())
    assert jobs.enqueue(jobs.Request(batch=1))["queued"]

    def failing(engine):
        assert jobs.current()["next_run"] == state["next_run"]
        jobs.configure(jobs.Settings(**(weekly | dict(cadence="manual"))))
        raise ValueError("simulated exception")

    with pytest.raises(ValueError):
        jobs.run_due(database, failing)
    assert jobs.current()["status"] == "failed"
    assert jobs.current()["next_run"] is None
    assert jobs.enqueue(jobs.Request(batch=2))["queued"]
    assert jobs.run_due(database, lambda _: [success])


def test_scheduled_and_manual_share_one_batch(database):
    from satori.research import pending_work

    with database.begin() as conn:
        conn.execute(jobs.schedule.update().values(next_run=sa.func.now()))
    assert pending_work(database)[2]
    assert jobs.enqueue(jobs.Request(batch=0))["queued"]
    assert jobs.run_due(database, lambda _: [success])
    assert jobs.current()["batch"] == 1
    assert not pending_work(database)[2]
    assert not jobs.run_due(database, lambda _: pytest.fail())


def test_disconnected_worker_does_not_replay_partial_batch(database):
    with database.begin() as conn:
        conn.execute(
            jobs.schedule.update().values(
                status="running", started_at=sa.func.now() - timedelta(minutes=20)
            )
        )
        assert conn.scalar(sa.select(jobs.pending()))
    assert not jobs.run_due(database, lambda _: pytest.fail())
    assert jobs.current()["status"] == "failed"
    with database.connect() as conn:
        assert not conn.scalar(sa.select(jobs.pending()))
