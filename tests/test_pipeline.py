import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from defusedxml.common import DTDForbidden
from fastapi.testclient import TestClient

from satori import db
from satori.api import app
from satori.connectors import arxiv
from satori.ingestion import ingest

SAMPLE = Path(__file__).with_name("fixtures").joinpath("synthetic.atom").read_bytes()
URL = "file:synthetic.atom"


@pytest.fixture
def database(monkeypatch):
    url = sa.make_url(os.environ["TEST_DATABASE_URL"])
    schema = "satori_test_" + uuid4().hex
    admin = sa.create_engine(url)
    with admin.begin() as conn:
        conn.execute(
            sa.text("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
        )
        conn.execute(sa.schema.CreateSchema(schema))
    test_url = url.update_query_dict({"options": f"-csearch_path={schema},public"})
    monkeypatch.setenv("DATABASE_URL", test_url.render_as_string(hide_password=False))
    db.engine.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
        yield db.engine()
    finally:
        db.engine().dispose()
        db.engine.cache_clear()
        with admin.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
        admin.dispose()


def test_normalization():
    paper = arxiv.normalize(arxiv.entries(SAMPLE)[0])
    assert paper.external_id == "9912.00000"
    assert paper.canonical_url == "https://arxiv.org/abs/9912.00000v1"
    assert paper.authors == ["Example Author"] and paper.topics == ["cs.AI", "cs.IR"]
    assert (
        paper.abstract
        == "A synthetic abstract for testing normalization and retrieval."
    )
    assert paper.published_at.isoformat() == "2025-12-01T12:30:00+00:00"


def test_xml_safety():
    with pytest.raises(DTDForbidden):
        arxiv.entries(b"<!DOCTYPE feed><feed/>")


def test_retry_after():
    url = arxiv.query_url("cat:cs.AI", 25)
    req = httpx.Request("GET", url)
    responses = iter(
        [
            httpx.Response(429, headers={"Retry-After": "8"}, request=req),
            httpx.Response(200, content=SAMPLE, request=req),
        ]
    )
    waits = []
    assert arxiv.fetch(url, lambda *a, **kw: next(responses), waits.append) == SAMPLE
    assert waits == [3, 8, 6]


def test_concurrent_replay_and_revision(database):
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: ingest(database, URL, lambda: SAMPLE), range(2)))
    newer = SAMPLE.replace(b"00000v1", b"00000v2")
    ingest(database, URL, lambda: newer)
    ingest(database, URL, lambda: SAMPLE)
    with database.connect() as conn:
        assert conn.scalar(sa.select(sa.func.count()).select_from(db.documents)) == 2
        assert (
            conn.scalar(
                sa.select(db.documents.c.version).where(
                    db.documents.c.external_id == "9912.00000"
                )
            )
            == 2
        )
        statuses = conn.execute(
            sa.select(db.runs.c.applied, db.runs.c.unchanged).order_by(db.runs.c.id)
        ).all()
        assert statuses == [(2, 0), (0, 2), (1, 1), (0, 2)]
        assert (
            conn.scalar(
                sa.select(db.raw_objects.c.body).where(
                    db.raw_objects.c.sha256 == hashlib.sha256(SAMPLE).hexdigest()
                )
            )
            == SAMPLE
        )


@pytest.mark.parametrize(
    "payload,status,stage",
    [
        (SAMPLE.replace(b"9912.00000v1", b"invalid"), "partial", "normalize"),
        (b"<broken", "failed", "parse"),
        (b"<html/>", "failed", "parse"),
    ],
)
def test_retain_bad_input(database, payload, status, stage):
    run_id = ingest(database, URL, lambda: payload)
    with database.connect() as conn:
        row = conn.execute(sa.select(db.runs).where(db.runs.c.id == run_id)).one()
        assert row.status == status and row.errors[0]["stage"] == stage
        assert row.raw_sha256 == hashlib.sha256(payload).hexdigest()


def test_network_failure(database):
    def unavailable():
        raise httpx.ConnectTimeout("Source timed out")

    ingest(database, URL, unavailable)
    row = TestClient(app).get("/api/v1/runs").json()[0]
    assert row["status"] == "failed" and row["errors"][0]["stage"] == "fetch"
    assert row["raw_sha256"] is None


def test_reader_api(database):
    ingest(database, URL, lambda: SAMPLE)
    api = TestClient(app)
    path = "/api/v1/documents"
    page = api.get(path, params={"page_size": 1}).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    item = page["items"][0]
    assert api.get(f"{path}/{item['id']}").json() == item
    assert (
        api.get(path, params={"page_size": 1, "page": 2}).json()["items"][0]["id"]
        != item["id"]
    )
    assert api.get(path, params={"q": "Memory", "topic": "cs.AI"}).json()["total"] == 1
    assert api.get(path, params={"q": "%"}).json()["total"] == 0
    assert api.get(path, params={"page": 0}).status_code == 422
    assert api.get(f"{path}/999").status_code == 404
    assert api.get("/api/v1/overview").json()["total"] == 2


def test_multi_source_records_and_observations(database):
    from satori.worker import replay

    fixtures = Path(__file__).with_name("fixtures")
    repo = (fixtures / "synthetic-repo.json").read_bytes()
    rss = (fixtures / "synthetic.rss").read_bytes()
    first = ingest(database, "file:repo", lambda: repo, source="github")
    newer = repo.replace(b'"stargazers_count":12', b'"stargazers_count":17')
    ingest(database, "file:repo", lambda: newer, source="github")
    replay(database, replay(database, first))
    ingest(database, "file:rss", lambda: rss, source="rss")
    ingest(database, "file:rss", lambda: rss, source="rss")
    ingest(database, URL, lambda: SAMPLE)
    api = TestClient(app)
    prefix = "/api/v1"
    assert api.get(prefix + "/overview").json()["sources"] == {
        "arxiv": 2,
        "rss": 1,
        "github": 1,
    }
    assert api.get(prefix + "/search", params={"q": "retrieval"}).json()["total"] == 3
    item = api.get(prefix + "/documents?source=github").json()["items"][0]
    assert item["attributes"]["stars"] == 17
    assert [
        p["stars"]
        for p in api.get(f"{prefix}/repositories/{item['id']}/snapshots").json()
    ] == [17, 12]
    path = f"{prefix}/collections/default/items/{item['id']}"
    assert (
        api.put(path, json={"note": "check API", "tags": ["library"]}).status_code
        == 204
    )
    assert api.put(path).status_code == 204
    saved = api.get(prefix + "/documents?saved=true").json()
    assert saved["total"] == 1 and saved["items"][0]["note"] == "check API"
    assert api.get(prefix + "/search?saved=true&q=library").json()["total"] == 1
    assert api.delete(path).status_code == 204
    assert api.get(prefix + "/documents?saved=true").json()["total"] == 0
    assert api.get(prefix + "/documents").json()["total"] == 4


def test_rss_rejects_unsafe_source(database):
    raw = Path(__file__).with_name("fixtures").joinpath("synthetic.rss").read_bytes()
    ingest(
        database,
        "file:bad",
        lambda: raw.replace(b"https://huggingface.co/blog/", b"javascript:"),
        source="rss",
    )
    latest = TestClient(app).get("/api/v1/runs").json()[0]
    assert latest["errors"][0]["stage"] == "normalize" and latest["raw_sha256"]


def test_backfill_resumes_after_page_budget(database, monkeypatch):
    from datetime import date
    from urllib.parse import parse_qs, urlsplit

    from satori.backfill import backfill

    fetched = []

    def page(url):
        start = int(parse_qs(urlsplit(url).query)["start"][0])
        fetched.append(start)
        result = SAMPLE.replace(
            b"<title>Synthetic test feed</title>",
            f'<totalResults xmlns="http://a9.com/-/spec/opensearch/1.1/">4</totalResults><startIndex xmlns="http://a9.com/-/spec/opensearch/1.1/">{start}</startIndex>'.encode(),
        )
        return result if start == 0 else result.replace(b"9912.", b"9911.")

    monkeypatch.setattr(arxiv, "fetch", page)
    args = (database, "cat:cs.AI", date(2025, 12, 1), date(2025, 12, 5), 2, 1)
    assert backfill(*args) == {"complete": False, "next_offset": 2, "pages_fetched": 1}
    assert backfill(*args) == {"complete": True, "next_offset": 4, "pages_fetched": 1}
    assert backfill(*args)["pages_fetched"] == 0 and fetched == [0, 2]


def test_conditional_http_fetch(monkeypatch):
    from satori.connectors.http import Payload, fetch

    previous = Payload(b"{}", '"source-revision"')

    def unchanged(url, headers, **options):
        assert headers["If-None-Match"] == previous.etag
        assert "Authorization" not in headers
        return httpx.Response(304, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", unchanged)
    assert (
        fetch("https://huggingface.co/blog/feed.xml", previous, github=False)
        == previous
    )


def test_analytics_and_local_snapshot(database, tmp_path):
    import duckdb

    from satori.export import export

    ingest(database, "https://export.arxiv.org/api/query?test", lambda: SAMPLE)
    api = TestClient(app)
    assert api.get("/api/v1/analytics").json()["sources"][0]["completed"] == 1
    assert api.get("/api/v1/analytics?days=0").status_code == 422
    path = tmp_path / "snapshot"
    assert export(database, path)["rows"]["documents"] == 2
    assert (path / "bronze" / hashlib.sha256(SAMPLE).hexdigest()).read_bytes() == SAMPLE
    with duckdb.connect() as local:
        assert local.execute(
            "select sum(documents) from read_parquet(?)",
            [str(path / "gold/publication_counts.parquet")],
        ).fetchone() == (2,)
        assert local.execute(
            "select count(*) from read_parquet(?)",
            [str(path / "silver/repo_snapshots.parquet")],
        ).fetchone() == (0,)
    with pytest.raises(FileExistsError):
        export(database, path)


def test_github_rate_limit_waits_before_retry(monkeypatch):
    from satori.connectors import http

    url = "https://api.github.com/repos/example/test"
    request = httpx.Request("GET", url)
    responses = iter(
        [
            httpx.Response(429, headers={"Retry-After": "7"}, request=request),
            httpx.Response(200, content=b"{}", request=request),
        ]
    )
    waits = []
    monkeypatch.setattr(httpx, "get", lambda *args, **kw: next(responses))
    monkeypatch.setattr(http.time, "sleep", waits.append)
    assert http.fetch(url, None, github=True).body == b"{}"
    assert waits == [7]


def test_bad_backfill_page_can_be_retried(database, monkeypatch):
    from datetime import date

    from satori.backfill import backfill

    pages = iter(
        [
            SAMPLE,
            SAMPLE.replace(
                b"<title>Synthetic test feed</title>",
                b'<totalResults xmlns="http://a9.com/-/spec/opensearch/1.1/">2</totalResults><startIndex xmlns="http://a9.com/-/spec/opensearch/1.1/">0</startIndex>',
            ),
        ]
    )
    monkeypatch.setattr(arxiv, "fetch", lambda url: next(pages))
    args = (database, "cat:cs.AI", date(2025, 1, 1), date(2025, 1, 1), 2, 1)
    with pytest.raises(RuntimeError):
        backfill(*args)
    assert backfill(*args)["complete"]


def test_backfill_splits_large_windows(database, monkeypatch):
    from datetime import date
    from urllib.parse import parse_qs, urlsplit

    from satori.backfill import backfill

    def page(url):
        query = parse_qs(urlsplit(url).query)["search_query"][0]
        wide = "202512010000 TO 202512022359" in query
        total = 10001 if wide else 2
        body = SAMPLE.replace(b"9912.", b"9911.") if "202512020000" in query else SAMPLE
        return body.replace(
            b"<title>Synthetic test feed</title>",
            f'<totalResults xmlns="http://a9.com/-/spec/opensearch/1.1/">{total}</totalResults><startIndex xmlns="http://a9.com/-/spec/opensearch/1.1/">0</startIndex>'.encode(),
        )

    monkeypatch.setattr(arxiv, "fetch", page)
    args = (database, "cat:cs.AI", date(2025, 12, 1), date(2025, 12, 2), 100, 2)
    assert backfill(*args) == {"complete": False, "next_offset": 2, "pages_fetched": 2}
    assert backfill(*args) == {"complete": True, "next_offset": 4, "pages_fetched": 1}
    assert TestClient(app).get("/api/v1/overview").json()["total"] == 4
