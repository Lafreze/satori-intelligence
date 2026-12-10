import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from satori import artifacts as a
from satori.api import app
from satori.artifact_collector import paper_page, record_release
from satori.catalog import archive
from satori.ingestion import ingest
from satori.watchtower import run_due

FIX = (Path(__file__).parent / "fixtures/synthetic.atom").read_bytes()
PAPER = "https://arxiv.org/abs/9912.00000"
REPO = "https://github.com/example/fixture"
NOW = datetime.now(UTC)
TODAY = (NOW - timedelta(hours=1)).isoformat()
ATOM = FIX.replace(b"2025-12-01T00:00:00Z", TODAY.encode()).replace(
    b"2025-12-02T10:00:00Z", TODAY.encode()
)


def test_four_kinds_and_revision_receipts(database):
    abstract = b"Our code is available at https://github.com/Example/Fixture. We provide weights at https://huggingface.co/example/model."
    raw = ATOM.replace(
        b"A synthetic abstract for testing normalization\n      and retrieval.",
        abstract,
    )
    ingest(database, "file:paper", lambda: raw)
    api = TestClient(app)
    with database.begin() as conn:
        card = {
            "id": "example/model",
            "sha": "b" * 40,
            "lastModified": TODAY,
            "cardData": {"datasets": ["example/data"]},
            "tags": ["arxiv:9912.00000"],
        }
        import json

        a.sync_card(
            conn,
            a.hub_node("model", "example/model"),
            card,
            archive(conn, json.dumps(card).encode()),
        )

    def edges(url):
        return api.get("/api/v1/artifacts/node", params={"url": url}).json()["edges"]

    e = next(
        e for e in edges(PAPER) if e["evidence"]["relation"] == "Code available at"
    )
    assert e["peer"]["url"] == REPO and e["outgoing"]
    assert e["evidence"]["checksum"] == hashlib.sha256(raw).hexdigest() and e[
        "evidence"
    ]["source"].endswith("v1")
    assert edges(REPO)[0]["peer"]["url"] == PAPER and not edges(REPO)[0]["outgoing"]
    model = next(x["peer"] for x in edges(PAPER) if x["peer"]["kind"] == "model")
    ds = next(x for x in edges(model["url"]) if x["peer"]["kind"] == "dataset")
    assert (
        ds["evidence"]["quote"] == "example/data"
        and ds["evidence"]["locator"] == "cardData.datasets"
    )
    assert edges(ds["peer"]["url"])[0]["peer"]["url"] == model["url"]
    assert (
        api.get(
            "/api/v1/artifacts", params={"q": "example/data", "kind": "dataset"}
        ).json()["total"]
        == 1
    )
    updated = raw.replace(b"9912.00000v1", b"9912.00000v2").replace(
        abstract, b"No current artifact links."
    )
    ingest(database, "file:new", lambda: updated)
    ingest(database, "file:old", lambda: raw)
    assert all(e["peer"]["url"] != REPO for e in edges(PAPER))


def test_original_topic_receives_release_and_negative_reproduction_once(database):
    ingest(database, "file:papers", lambda: ATOM)
    api = TestClient(app)
    base = "/api/v1/watchtower"
    wid = api.post(
        base,
        json={
            "name": "Original topic",
            "settings": {"keywords": ["memory"], "sources": ["arxiv"], "limit": 2},
        },
    ).json()["id"]
    path = f"{base}/{wid}"
    assert run_due(database)

    def refresh():
        assert api.post(path + "/run").is_success and run_due(database)
        return api.get(path).json()["reports"][0]

    with database.begin() as conn:
        # The original arXiv record is unchanged when the registry adds a repository.
        data = {"id": "9912.00000", "githubRepo": REPO}
        import json

        paper_page(conn, a.paper_node(data["id"]), data, json.dumps(data).encode(), NOW)
        rel = {
            "id": 512,
            "tag_name": "v1.2",
            "html_url": REPO + "/releases/tag/v1.2",
            "published_at": TODAY,
            "body": "Release notes.",
        }
        record_release(conn, a.linked_url(REPO), rel, NOW)
    # Follow-up has no topic keywords. It explicitly names the original work.
    raw = ATOM.replace(b"9912.00001v1", b"9912.00001v2").replace(
        b"A second synthetic abstract.",
        b"We failed to reproduce the result of arXiv:9912.00000. We found an accuracy of 63% on the stated split.",
    )
    ingest(database, "file:follow-up", lambda: raw)
    first = refresh()
    second = refresh()
    assert first["remaining"] == 1 and second["remaining"] == 0 and first["alert"]
    updates = first["developments"] + second["developments"]
    assert {v["kind"] for v in updates} == {
        "Code availability",
        "Code release",
        "Reported reproduction",
    }
    assert all(v["paper"] == PAPER for v in updates)
    release = next(v for v in updates if v["kind"] == "Code release")
    assert [e["relation"] for e in release["evidence"]] == [
        "Code available at",
        "Published release",
    ]
    rep = next(v for v in updates if v["kind"] == "Reported reproduction")
    assert (
        "failed" in rep["evidence"][0]["quote"] and "63%" in rep["evidence"][0]["quote"]
    )
    assert api.get(path + "?public_only=true").status_code == 404
    with database.begin() as conn:
        record_release(conn, a.linked_url(REPO), rel, datetime.now(UTC))
    assert refresh()["developments"] == []
    assert (
        next(x for x in api.get(path).json()["reports"] if x["id"] == first["id"])
        == first
    )


def test_ambiguous_mentions_do_not_generate_updates():
    paper = a.paper_node("9912.00001")
    for statement in (
        "We plan to reproduce arXiv:9912.00000.",
        "We release a reproducibility checklist for arXiv:9912.00000.",
        "Our code will be available at " + REPO + ".",
        "We compare with the code at " + REPO + ".",
        "There is no code available at " + REPO + ".",
    ):
        assert not {e.relation for e in a.extract(paper, statement, "abstract")} & {
            "Reports reproduction of",
            "Code available at",
        }
    assert a.linked_url("https://github.com.example.test/example/fixture") is None


def test_parenthesized_code_requires_explicit_availability():
    paper = a.paper_node("9912.00000")
    for ending, available in [
        (
            " and benchmark dataset (https://huggingface.co/datasets/example/data) are publicly available.",
            True,
        ),
        (" is now available.", True),
        (" is not available.", False),
        (" may be released.", False),
    ]:
        edges = a.extract(
            paper, "The evaluation code (" + REPO + ")" + ending, "abstract"
        )
        assert any(e.relation == "Code available at" for e in edges) == available
