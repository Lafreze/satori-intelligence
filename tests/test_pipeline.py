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
