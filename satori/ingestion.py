import hashlib
import json
import logging
from collections.abc import Callable
from urllib.parse import parse_qs, urlsplit

import sqlalchemy as sa
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert

from satori import artifacts, db
from satori.connectors import arxiv, github, rss
from satori.connectors.http import Payload
from satori.schemas import Issue, Source, SourceDocument

logger = logging.getLogger(__name__)
CONNECTORS = {"arxiv": arxiv, "github": github, "rss": rss}
Loader = Callable[[], bytes | Payload]
WORKER_LOCK = 730125


def normalize(source, url, record):
    if source == "rss":
        return rss.normalize(record, url if url in rss.FEEDS else rss.FEED_URL)
    return CONNECTORS[source].normalize(record)


def record_error(stage: str, message: str, entry: int | None = None) -> dict:
    issue = Issue(stage=stage, message=message, entry=entry).model_dump()
    logger.error(json.dumps(issue))
    return issue


def upsert(
    conn: sa.Connection, paper: SourceDocument, run_id: int, checksum: str
) -> bool:
    values = paper.model_dump() | {"run_id": run_id}
    stmt = insert(db.documents).values(**values)
    excluded = stmt.excluded
    # Replays and out-of-order imports must preserve the newest source revision.
    newer = sa.tuple_(excluded.version, excluded.updated_at) > sa.tuple_(
        db.documents.c.version,
        db.documents.c.updated_at,
    )
    if paper.source != "arxiv":
        # A poll can observe a changed star count or title with the same source date.
        changed = sa.or_(
            *(
                excluded[k].is_distinct_from(db.documents.c[k])
                for k in (
                    "attributes",
                    "title",
                    "abstract",
                    "topics",
                    "authors",
                    "canonical_url",
                )
            )
        )
        newer = sa.or_(
            newer,
            sa.and_(
                excluded.updated_at == db.documents.c.updated_at,
                excluded.run_id > db.documents.c.run_id,
                changed,
            ),
        )
    merged = stmt.on_conflict_do_update(
        constraint="uq_documents_source_id",
        where=newer,
        set_={key: excluded[key] for key in values} | {"ingested_at": sa.func.now()},
    )
    doc_id = conn.scalar(merged.returning(db.documents.c.id))
    applied = doc_id is not None
    if applied:
        artifacts.sync_document(conn, paper, doc_id, run_id, checksum)
    if paper.source == "github":
        if doc_id is None:
            doc_id = conn.scalar(
                sa.select(db.documents.c.id).where(
                    db.documents.c.source == "github",
                    db.documents.c.external_id == paper.external_id,
                )
            )
        metrics = {
            key: paper.attributes[key] for key in ("stars", "forks", "open_issues")
        }
        conn.execute(
            insert(db.snapshots)
            .values(document_id=doc_id, run_id=run_id, **metrics)
            .on_conflict_do_nothing()
        )
    return applied


def ingest(
    engine: sa.Engine,
    url: str,
    load: Loader,
    *,
    source: Source = "arxiv",
    replay_of: int | None = None,
) -> int:
    """Serialize source access across processes. Commit the receipt before parsing."""
    with engine.connect() as conn:
        conn.execute(sa.text("SELECT pg_advisory_lock(:key)"), {"key": WORKER_LOCK})
        conn.commit()
        try:
            return _run(conn, url, load, source, replay_of)
        finally:
            conn.rollback()
            conn.execute(
                sa.text("SELECT pg_advisory_unlock(:key)"), {"key": WORKER_LOCK}
            )
            conn.commit()


def _run(
    conn: sa.Connection, url: str, load: Loader, source: Source, replay_of: int | None
) -> int:
    with conn.begin():
        conn.execute(
            db.runs.update()
            .where(db.runs.c.status == "running")
            .values(
                status="failed",
                finished_at=sa.func.now(),
                errors=[
                    {
                        "stage": "interrupted",
                        "message": "Previous worker exited before completion",
                    }
                ],
            )
        )
        run_id = conn.execute(
            db.runs.insert()
            .values(
                source=source,
                replay_of=replay_of,
                request_url=url,
                status="running",
                errors=[],
            )
            .returning(db.runs.c.id)
        ).scalar_one()
    stage = "fetch"
    try:
        fetched = load()
        response = fetched if isinstance(fetched, Payload) else Payload(fetched)
        payload = response.body
        stage = "archive"
        digest = hashlib.sha256(payload).hexdigest()
        with conn.begin():
            conn.execute(
                insert(db.raw_objects)
                .values(sha256=digest, body=payload)
                .on_conflict_do_nothing()
            )
            conn.execute(
                db.runs.update()
                .where(db.runs.c.id == run_id)
                .values(raw_sha256=digest, etag=response.etag)
            )
        stage = "parse"
        connector = CONNECTORS[source]
        params = parse_qs(urlsplit(url).query)
        if source == "arxiv" and params.get("sortBy") == ["submittedDate"]:
            records = arxiv.entries(payload, expected_start=int(params["start"][0]))
        else:
            records = connector.entries(payload)
        issues = []
        applied = unchanged = 0
        stage = "persist"
        with conn.begin():
            for index, record in enumerate(records, start=1):
                try:
                    paper = normalize(source, url, record)
                except (ValueError, ValidationError) as exc:
                    message = (
                        str(exc)
                        if not isinstance(exc, ValidationError)
                        else str(exc.errors(include_input=False, include_url=False))
                    )
                    issues.append(record_error("normalize", message, index))
                    continue
                if upsert(conn, paper, replay_of or run_id, digest):
                    applied += 1
                else:
                    unchanged += 1
            status = "completed"
            if issues:
                status = "partial" if applied + unchanged else "failed"
            conn.execute(
                db.runs.update()
                .where(db.runs.c.id == run_id)
                .values(
                    status=status,
                    finished_at=sa.func.now(),
                    applied=applied,
                    unchanged=unchanged,
                    errors=issues,
                )
            )
    except Exception as exc:
        # SQL errors may contain full bound rows. Store only the safe error class.
        message = (
            type(exc).__name__ if isinstance(exc, sa.exc.SQLAlchemyError) else str(exc)
        )
        with conn.begin():
            conn.execute(
                db.runs.update()
                .where(db.runs.c.id == run_id)
                .values(
                    status="failed",
                    finished_at=sa.func.now(),
                    errors=[record_error(stage, message)],
                )
            )
    return run_id
