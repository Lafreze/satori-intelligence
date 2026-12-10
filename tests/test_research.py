import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from satori import db
from satori.api import app
from satori.embeddings import index_batch
from satori.ingestion import ingest
from satori.research import work_one

FIXTURES = Path(__file__).with_name("fixtures")
SAMPLE = (FIXTURES / "synthetic.atom").read_bytes()
API = "/api/v1"
QUESTION = "Which research concerns memory retrieval?"


@pytest.fixture
def workspace(database):
    ingest(database, "file:test-atom", lambda: SAMPLE)
    ingest(
        database, "file:test-rss", (FIXTURES / "synthetic.rss").read_bytes, source="rss"
    )
    assert index_batch(database) == 3
    return TestClient(app)


def test_rankings_use_scope_and_current_revision(database, workspace):
    api = workspace
    route = API + "/search/ranked"
    params = {"q": "memory retrieval", "source": "arxiv", "limit": 1}
    result = api.get(route, params=params).json()
    assert result["indexed"] == result["eligible"] == 2
    first = result["hits"][0]
    assert first["document"]["external_id"] == "9912.00000"
    assert first["lexical_rank"] == first["semantic_rank"] == 1
    assert first["score"] == pytest.approx(2 / 61)
    for mode, missing in [("semantic", "lexical_rank"), ("lexical", "semantic_rank")]:
        assert (
            api.get(route, params=params | {"mode": mode}).json()["hits"][0][missing]
            is None
        )
    assert api.get(route, params=params | {"since": "2026-01-01"}).json()["hits"] == []
    assert (
        api.get(
            route, params=params | {"since": "2026-01-01", "until": "2025-01-01"}
        ).status_code
        == 422
    )
    ingest(
        database,
        "file:revision",
        lambda: SAMPLE.replace(b"9912.00000v1", b"9912.00000v2"),
    )
    stale = api.get(route, params=params).json()
    assert stale["indexed"] == 1 and stale["hits"][0]["semantic_rank"] is None
    assert index_batch(database) == 1
    assert index_batch(database) == 0


def test_jobs_idempotency_snapshot_and_event_resume(database, workspace):
    api = workspace
    request = {
        "question": QUESTION,
        "source": "arxiv",
        "request_key": str(uuid4()),
        "max_sources": 1,
    }
    response = api.post(API + "/research", json=request)
    assert response.status_code == 202
    pid = response.json()["id"]
    assert api.post(API + "/research", json=request).json()["id"] == pid
    assert (
        api.post(
            API + "/research", json=request | {"question": "Changed question?"}
        ).status_code
        == 422
    )
    path = f"{API}/research/{pid}"
    assert api.get(path + "/report").status_code == 409
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: work_one(database), range(2))) == [False, True]
    assert api.get(path).json()["status"] == "Completed"
    report = api.get(path + "/report").json()
    e = report["evidence"][0]
    before = api.get(API + f"/documents/{e['document_id']}").json()
    assert e["quote"] == before[e["field"]][e["start"] : e["end"]]
    ingest(
        database,
        "file:revision",
        lambda: SAMPLE.replace(b"9912.00000v1", b"9912.00000v2").replace(
            b"A synthetic abstract", b"A revised abstract"
        ),
    )
    assert api.get(path + "/report").json() == report
    events = api.get(path + "/timeline").json()
    assert [e["status"] for e in events] == [
        "Queued",
        "Planning",
        "Retrieving",
        "Analyzing",
        "Verifying",
        "Completed",
    ]
    stream = api.get(path + "/events", headers={"Last-Event-ID": str(events[-2]["id"])})
    assert (
        stream.status_code == 200
        and stream.text.count("data: ") == 1
        and "Completed" in stream.text
    )


def test_refuse_mismatching_archive(database, workspace):
    with database.begin() as conn:
        conn.execute(
            db.documents.update()
            .where(db.documents.c.source == "arxiv")
            .values(abstract="Text introduced after collection.")
        )
    pid = workspace.post(
        API + "/research", json={"question": QUESTION, "source": "arxiv"}
    ).json()["id"]
    work_one(database)
    assert workspace.get(f"{API}/research/{pid}").json()["status"] == "NeedsReview"
    assert not workspace.get(f"{API}/research/{pid}/report").json()["evidence"]


def test_cancel_and_empty_scope(database, workspace):
    pid = workspace.post(API + "/research", json={"question": QUESTION}).json()["id"]
    assert (
        workspace.post(f"{API}/research/{pid}/cancel").json()["status"] == "Cancelled"
    )
    assert not work_one(database)
    empty = workspace.post(
        API + "/research", json={"question": QUESTION, "source": "github"}
    ).json()["id"]
    work_one(database)
    assert workspace.get(f"{API}/research/{empty}").json()["status"] == "NeedsReview"
    assert workspace.get(f"{API}/research/{empty}/report").json()["evidence"] == []


@pytest.mark.parametrize(
    ("citations", "reason", "language", "status"),
    [
        ([1], "stop", "English", "Completed"),
        ([1], "stop", "Chinese", "NeedsReview"),
        ([1], "stop", "Japanese", "NeedsReview"),
        ([99], "stop", "English", "NeedsReview"),
        ([1], "length", "English", "BudgetExceeded"),
    ],
)
def test_model_verification(
    database, workspace, monkeypatch, citations, reason, language, status
):
    from satori import reports

    monkeypatch.setenv("RESEARCH_MODEL_URL", "http://localhost/test")
    monkeypatch.setenv("RESEARCH_MODEL", "fixture-model")

    def generate(url, headers, json, timeout):
        assert json["max_tokens"] == 256 and len(json["messages"]) == 2
        assert url == "http://localhost/test/chat/completions"
        content = sampled_finding(citations)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"message": {"content": content}, "finish_reason": reason}],
                "usage": {"prompt_tokens": 180, "completion_tokens": 35},
            },
        )

    monkeypatch.setattr(reports.httpx, "post", generate)
    pid = workspace.post(
        API + "/research",
        json={
            "question": QUESTION,
            "synthesis": True,
            "max_output_tokens": 256,
            "language": language,
        },
    ).json()["id"]
    work_one(database)
    assert workspace.get(f"{API}/research/{pid}").json()["status"] == status
    report = workspace.get(f"{API}/research/{pid}/report").json()
    assert report["evidence"] and bool(report["findings"]) == (status == "Completed")
    if report["findings"]:
        path = f"{API}/research/{pid}"
        review = {"verdict": "Partly supported", "note": "Check the cited population."}
        assert workspace.put(path + "/reviews/0", json=review).status_code == 200
        assert workspace.get(path + "/reviews").json()[0]["note"] == review["note"]
        assert workspace.put(path + "/reviews/999", json=review).status_code == 404
    assert report["usage"] == {"prompt_tokens": 180, "completion_tokens": 35}


def sampled_finding(citations):
    return json.dumps(
        {
            "findings": [
                {
                    "text": "A synthetic source describes retrieval.",
                    "citations": citations,
                }
            ]
        }
    )


def test_cancel_during_synthesis_wins_terminal_race(database, workspace, monkeypatch):
    from threading import Event

    from satori import research
    from satori.reports import Finding, Synthesis

    started, release = Event(), Event()
    monkeypatch.setenv("RESEARCH_MODEL_URL", "http://localhost/test")
    monkeypatch.setenv("RESEARCH_MODEL", "fixture")

    def delayed(*args):
        started.set()
        assert release.wait(5)
        return Synthesis(findings=[Finding(text="Test", citations=[1])]), {}

    monkeypatch.setattr(research, "synthesize", delayed)
    pid = workspace.post(
        API + "/research", json={"question": QUESTION, "synthesis": True}
    ).json()["id"]
    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(work_one, database)
        try:
            assert started.wait(5)
            assert (
                workspace.post(f"{API}/research/{pid}/cancel").json()["status"]
                == "Cancelled"
            )
        finally:
            release.set()
        assert pending.result()
    assert workspace.get(f"{API}/research/{pid}").json()["status"] == "Cancelled"
    assert not workspace.get(f"{API}/research/{pid}/report").json()["findings"]


def test_abandoned_model_call_enters_review(database, workspace, monkeypatch):
    monkeypatch.setenv("RESEARCH_MODEL_URL", "http://localhost/test")
    monkeypatch.setenv("RESEARCH_MODEL", "fixture")
    pid = workspace.post(
        API + "/research", json={"question": QUESTION, "synthesis": True}
    ).json()["id"]
    with database.begin() as conn:
        conn.execute(
            db.projects.update()
            .where(db.projects.c.id == pid)
            .values(status="Analyzing")
        )
    work_one(database)
    assert workspace.get(f"{API}/research/{pid}").json()["status"] == "NeedsReview"
