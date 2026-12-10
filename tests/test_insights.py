from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from satori import db
from satori.api import app
from satori.ingestion import ingest
from satori.insights import repo_activity, trend_data

ATOM = (Path(__file__).parent / "fixtures/synthetic.atom").read_bytes()
REPO = (Path(__file__).parent / "fixtures/synthetic-repo.json").read_bytes()
BASE = "/api/v1/insights"


def test_mentions_refresh_on_revision_and_graph_is_sourced(database):
    first = ingest(database, "file:original", lambda: ATOM)
    api = TestClient(app)
    graph = api.get(BASE + "/graph?topic=agent-memory").json()
    assert graph["total"] == 1
    edge = graph["edges"][0]
    assert edge["field"] == "title" and "memory retrieval" in edge["quote"]
    assert edge["record"]["run_id"] == first and len(edge["record"]["checksum"]) == 64
    doc_id = edge["record"]["id"]
    neighbors = api.get(BASE + f"/graph?document_id={doc_id}").json()["edges"]
    assert {e["relation"] for e in neighbors} == {
        "AUTHORED_BY",
        "CLASSIFIED_AS",
        "MENTIONS",
    }
    newer = ATOM.replace(b"memory retrieval", b"AI agents and AI agents").replace(
        b"9912.00000v1", b"9912.00000v2"
    )
    ingest(database, "file:revision", lambda: newer)
    ingest(database, "file:stale", lambda: ATOM)
    assert api.get(BASE + "/graph?topic=agent-memory").json()["total"] == 0
    result = api.get(BASE + "/graph?topic=ai-agents").json()
    assert result["total"] == 1 and result["edges"][0]["record"]["version"] == 2
    assert api.get(BASE + "/graph?topic=unknown").status_code == 404
    assert api.get(BASE + "/graph?topic=ai-agents&page=2").status_code == 404


def test_trends_use_equal_complete_utc_periods_and_total_source_volume(database):
    ingest(database, "file:initial", lambda: ATOM)
    cutoff = date(2025, 12, 8)

    def memory(report):
        return next(t for t in report["topics"] if t["slug"] == "agent-memory")

    with database.begin() as conn:
        conn.execute(
            db.documents.update()
            .where(db.documents.c.external_id == "9912.00001")
            .values(published_at=datetime(2025, 11, 30, 23, 59, tzinfo=UTC))
        )
    data = trend_data(database, 7, "arxiv", cutoff)
    assert data["since"] == date(2025, 12, 1) and data["until"] == date(2025, 12, 7)
    assert data["current"] == data["previous"] == 1
    topic = memory(data)
    assert (
        topic["current"] == 1
        and topic["previous"] == 0
        and topic["share_change"] == 100
    )
    assert topic["series"] == [0] * 7 + [1] + [0] * 6 and topic["sources"] == {
        "arxiv": 1
    }
    assert memory(trend_data(database, 7, "rss", cutoff))["share_change"] is None
    with database.begin() as conn:
        conn.execute(
            db.documents.update().values(published_at=datetime(2025, 12, 8, tzinfo=UTC))
        )
    assert trend_data(database, 7, None, cutoff)["current"] == 0


def test_repo_counts_use_observations_within_window(database):
    now = datetime.now(UTC)
    ingest(database, "file:repo", lambda: REPO, source="github")
    with database.connect() as conn:
        rows = repo_activity(conn, now - timedelta(days=1), now + timedelta(days=1))
        assert len(rows) == 1 and rows[0]["observations"] == 1
        assert not repo_activity(conn, now - timedelta(days=2), now - timedelta(days=1))
