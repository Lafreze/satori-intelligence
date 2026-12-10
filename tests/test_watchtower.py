from datetime import UTC, datetime, timedelta
from pathlib import Path

import sqlalchemy as sa
from fastapi.testclient import TestClient

from satori import db
from satori.api import app
from satori.ingestion import ingest
from satori.watchtower import Settings, next_slot, run_due

SAMPLE = (Path(__file__).parent / "fixtures/synthetic.atom").read_bytes()
BASE = "/api/v1/watchtower"
DEFINITION = {
    "name": "Memory",
    "settings": {"keywords": ["memory"], "sources": ["arxiv"], "language": "zh"},
}


def test_weekly_jst_boundary():
    settings = Settings(**DEFINITION["settings"])
    boundary = datetime(2026, 12, 9, 3, tzinfo=UTC)
    assert next_slot(settings, boundary - timedelta(seconds=1)) == boundary
    assert next_slot(settings, boundary) == boundary + timedelta(days=7)
    assert next_slot(
        settings.model_copy(update={"cadence": "daily"}), boundary
    ) == boundary + timedelta(days=1)


def test_history_and_public_visibility(database):
    api = TestClient(app)
    ingest(database, "file:source", lambda: SAMPLE)
    wid = api.post(BASE, json=DEFINITION).json()["id"]
    path = f"{BASE}/{wid}"
    assert api.get(path + "?public_only=true").status_code == 404
    assert api.get(BASE + "?public_only=true").json() == []
    now = datetime.now(UTC)
    assert run_due(database, now)
    assert not run_due(database, now)
    first = api.get(path).json()["reports"][0]
    assert first["items"][0]["previous"] is None and first["alert"]
    assert "新增 1" in first["summary"]
    assert api.post(path + "/pause").is_success
    assert not run_due(database, now + timedelta(days=14))
    assert api.post(path + "/run").status_code == 409
    assert api.post(path + "/resume").is_success
    assert run_due(database)
    assert api.get(path).json()["reports"][0]["items"] == []
    ingest(
        database,
        "file:revised",
        lambda: SAMPLE.replace(b"9912.00000v1", b"9912.00000v2"),
    )
    assert api.post(path + "/run").is_success and run_due(database)
    latest = api.get(path).json()["reports"][0]
    item = latest["items"][0]
    assert item["version"] == 2 and item["previous"]["version"] == 1
    assert latest["id"] != first["id"] and latest["alert"]
    assert api.put(path, json=DEFINITION | {"public": True}).is_success
    reports = api.get(path + "?public_only=true").json()["reports"]
    assert reports[-1] == first and reports[0] == latest
    assert api.put(path, json=DEFINITION).is_success
    assert api.get(path + "?public_only=true").status_code == 404


def test_public_documents_redact_collection(database):
    api = TestClient(app)
    ingest(database, "file:source", lambda: SAMPLE)
    with database.begin() as conn:
        doc = conn.scalar(sa.select(db.documents.c.id).limit(1))
        conn.execute(
            db.bookmarks.insert().values(
                document_id=doc, note="private note", tags=["private"]
            )
        )
    for path in [
        "documents?public_view=true",
        f"documents/{doc}?public_view=true",
        "search/ranked?q=memory&mode=lexical&public_view=true",
    ]:
        response = api.get("/api/v1/" + path)
        assert response.is_success
        assert (
            "private note" not in response.text and '"saved":true' not in response.text
        )
    assert api.get("/api/v1/documents?saved=true&public_view=true").status_code == 403


def test_automatic_next_period_without_manual_trigger(database):
    api = TestClient(app)
    ingest(database, "file:source", lambda: SAMPLE)
    settings = DEFINITION["settings"] | {
        "cadence": "daily",
        "clock": "09:00",
        "language": "ja",
    }
    wid = api.post(BASE, json=DEFINITION | {"settings": settings}).json()["id"]
    assert run_due(database)
    details = api.get(f"{BASE}/{wid}").json()
    deadline = datetime.fromisoformat(details["next_run"])
    assert not run_due(database, deadline - timedelta(seconds=1))
    assert run_due(database, deadline)
    reports = api.get(f"{BASE}/{wid}").json()["reports"]
    assert [r["summary"] for r in reports] == [
        "新規 0 件・更新 0 件",
        "新規 1 件・更新 0 件",
    ]
    assert not run_due(database, deadline)
