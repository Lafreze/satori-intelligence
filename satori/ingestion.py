import hashlib
import json
import logging
from collections.abc import Callable

import sqlalchemy as sa
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.connectors.arxiv import entries, normalize
from satori.schemas import Issue, Paper

logger = logging.getLogger(__name__)
WORKER_LOCK = 730125


def record_error(stage: str, message: str, entry: int | None = None) -> dict:
    issue = Issue(stage=stage, message=message, entry=entry).model_dump()
    logger.error(json.dumps(issue))
    return issue


def upsert(conn: sa.Connection, paper: Paper, run_id: int) -> bool:
    values = paper.model_dump() | {"run_id": run_id}
    stmt = insert(db.documents).values(**values)
    excluded = stmt.excluded
    # Replays and out-of-order imports must preserve the newest source revision.
    newer = sa.tuple_(excluded.version, excluded.updated_at) > sa.tuple_(
        db.documents.c.version,
        db.documents.c.updated_at,
    )
    merged = stmt.on_conflict_do_update(
        constraint="uq_documents_source_id",
        where=newer,
        set_={key: excluded[key] for key in values} | {"ingested_at": sa.func.now()},
    )
    return conn.scalar(merged.returning(db.documents.c.id)) is not None


def ingest(engine: sa.Engine, url: str, load: Callable[[], bytes]) -> int:
    """Serialize source access across processes. Commit the receipt before parsing."""
    with engine.connect() as conn:
        conn.execute(sa.text("SELECT pg_advisory_lock(:key)"), {"key": WORKER_LOCK})
        conn.commit()
        try:
            return _run(conn, url, load)
        finally:
            conn.rollback()
            conn.execute(
                sa.text("SELECT pg_advisory_unlock(:key)"), {"key": WORKER_LOCK}
            )
            conn.commit()


def _run(conn: sa.Connection, url: str, load: Callable[[], bytes]) -> int:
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
                source="arxiv",
                request_url=url,
                status="running",
                errors=[],
            )
            .returning(db.runs.c.id)
        ).scalar_one()
    stage = "fetch"
    try:
        payload = load()
        stage = "archive"
        digest = hashlib.sha256(payload).hexdigest()
        with conn.begin():
            conn.execute(
                insert(db.raw_objects)
                .values(sha256=digest, body=payload)
                .on_conflict_do_nothing()
            )
            conn.execute(
                db.runs.update().where(db.runs.c.id == run_id).values(raw_sha256=digest)
            )
        stage = "parse"
        records = entries(payload)
        issues = []
        applied = unchanged = 0
        stage = "persist"
        with conn.begin():
            for index, record in enumerate(records, start=1):
                try:
                    paper = normalize(record)
                except (ValueError, ValidationError) as exc:
                    message = (
                        str(exc)
                        if not isinstance(exc, ValidationError)
                        else str(exc.errors(include_input=False, include_url=False))
                    )
                    issues.append(record_error("normalize", message, index))
                    continue
                if upsert(conn, paper, run_id):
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
