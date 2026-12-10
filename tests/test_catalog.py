import hashlib
from pathlib import Path

import httpx
import sqlalchemy as sa
from fastapi.testclient import TestClient

from satori import catalog, db
from satori.api import app
from satori.ingestion import ingest
from satori.reports import Evidence, archived_matches

FIX = Path(__file__).parent / "fixtures"


def test_publisher_attribution_and_archived_excerpt(database):
    feed = "https://openai.com/news/rss.xml"
    raw = (
        (FIX / "synthetic.rss")
        .read_bytes()
        .replace(b"https://huggingface.co/blog/", b"https://openai.com/index/")
        .replace(
            b"</guid>",
            b"</guid><description>Agent memory &amp;amp; tools.</description>",
        )
    )
    run = ingest(database, feed, lambda: raw, source="rss")
    client = TestClient(app)
    doc = client.get("/api/v1/documents?publisher=OpenAI").json()["items"][0]
    assert doc["authors"] == ["OpenAI"] and doc["abstract"] == "Agent memory & tools."
    assert client.get("/api/v1/documents?publisher=Google").json()["total"] == 0
    evidence = Evidence(
        number=1,
        document_id=doc["id"],
        external_id=doc["external_id"],
        title=doc["title"],
        version=1,
        field="abstract",
        quote=doc["abstract"],
        start=0,
        end=len(doc["abstract"]),
        url=doc["canonical_url"],
        source="rss",
        run_id=run,
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        lexical_rank=1,
        semantic_rank=None,
    )
    assert archived_matches(database, [evidence])


def test_citations_and_model_history(database):
    ingest(database, "file:test", lambda: (FIX / "synthetic.atom").read_bytes())
    source = "https://openalex.org/W1"
    target = "https://openalex.org/W2"

    def reply(req):
        if req.url.host == "huggingface.co":
            return httpx.Response(
                200,
                json={
                    "id": "demo/model",
                    "sha": "a" * 40,
                    "lastModified": "2026-01-02T00:00:00Z",
                    "cardData": {"license": "mit"},
                },
            )
        if req.url.params["filter"].startswith("openalex:"):
            return httpx.Response(
                200, json={"results": [{"id": target, "title": "Referenced work"}]}
            )
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": source,
                        "doi": "https://doi.org/10.48550/arXiv.9912.00000",
                        "title": "Source work",
                        "referenced_works": [target, target],
                    },
                    {
                        "id": target,
                        "doi": "https://doi.org/10.48550/arxiv.9912.00001",
                        "title": "Referenced work",
                        "referenced_works": [],
                    },
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        catalog.refresh_references(database, client)
        catalog.refresh_model(database, client, "demo/model")
        catalog.refresh_model(database, client, "demo/model")
    api = TestClient(app)
    assert len(api.get("/api/v1/insights/models").json()) == 1
    doc = api.get("/api/v1/insights/bibliography").json()[0]
    edges = api.get(
        "/api/v1/insights/graph", params={"document_id": doc["document_id"]}
    ).json()["edges"]
    edge = next(e for e in edges if e["relation"] == "CITES")
    assert (
        edge["label"] == "Referenced work"
        and edge["evidence_url"] == source
        and edge["target"] == target
    )
    back = api.get(
        "/api/v1/insights/graph", params={"document_id": edge["target_document"]}
    ).json()["edges"]
    assert (
        next(e for e in back if e["relation"] == "CITED_BY")["target_document"]
        == doc["document_id"]
    )
    with database.connect() as conn:
        body = conn.scalar(
            sa.select(db.raw_objects.c.body).where(
                db.raw_objects.c.sha256 == edge["evidence_checksum"]
            )
        )
        assert hashlib.sha256(body).hexdigest() == edge["evidence_checksum"]
