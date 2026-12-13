"""Single workspace collection queue. Only the owner web tier exposes these controls."""

from datetime import UTC, datetime, timedelta
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel, Field

from satori import db
from satori.schedule import next_slot

router = APIRouter(prefix="/api/v1/collection")
schedule = db.collection_schedule
BATCH_LOCK = 730129


class Settings(BaseModel):
    cadence: Literal["weekly", "daily", "manual"]
    weekday: int = Field(ge=0, le=6)
    clock: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")


class Request(BaseModel):
    batch: int = Field(ge=0)


@router.get("")
def current():
    with db.engine().connect() as conn:
        return dict(conn.execute(sa.select(schedule)).mappings().one())


@router.put("")
def configure(settings: Settings):
    with db.engine().begin() as conn:
        slot = (
            None
            if settings.cadence == "manual"
            else next_slot(settings, datetime.now(UTC))
        )
        conn.execute(
            schedule.update().values(settings=settings.model_dump(), next_run=slot)
        )
    return {"next_run": slot}


@router.post("/run")
def enqueue(request: Request):
    # Only the first submission from the displayed batch can advance the queue.
    c = schedule.c
    with db.engine().begin() as conn:
        changed = conn.execute(
            schedule.update()
            .where(c.batch == request.batch, c.status.not_in(("queued", "running")))
            .values(
                batch=c.batch + 1,
                status="queued",
                trigger="manual",
                started_at=None,
                finished_at=None,
                result=None,
            )
        )
        return {"queued": changed.rowcount == 1}


def pending():
    c = schedule.c
    return sa.exists().where(
        sa.or_(
            c.status == "queued",
            sa.and_(c.status != "running", c.next_run <= sa.func.now()),
            sa.and_(
                c.status == "running",
                c.started_at < sa.func.now() - timedelta(minutes=15),
            ),
        )
    )


def claim(conn, now: datetime):
    row = conn.execute(sa.select(schedule).with_for_update()).one()
    if row.status == "running":
        # Obtaining the session lock proves the previous collector disconnected.
        # Don't replay a partly committed batch in a crash loop.
        conn.execute(schedule.update().values(status="failed", finished_at=now))
        return False
    due = row.next_run is not None and row.next_run <= now
    manual = row.status == "queued"
    if not (manual or due):
        return False
    slot = next_slot(Settings(**row.settings), now) if due else row.next_run
    conn.execute(
        schedule.update().values(
            batch=row.batch if manual else row.batch + 1,
            status="running",
            trigger="manual" if manual else "scheduled",
            next_run=slot,
            started_at=now,
            finished_at=None,
            result=None,
        )
    )
    return True


def run_due(engine, collect):
    # Hold only a session lock during network I/O. Settings remain editable.
    with engine.connect() as conn:
        if not conn.scalar(sa.select(sa.func.pg_try_advisory_lock(BATCH_LOCK))):
            return False
        try:
            claimed = claim(conn, datetime.now(UTC))
            conn.commit()
            if not claimed:
                return False
            status, result = "failed", None
            try:
                rows = collect(engine)
                issues = sum(r["status"] != "completed" for r in rows)
                if issues == 0 and rows:
                    status = "completed"
                elif any(r["status"] != "failed" for r in rows):
                    status = "partial"
                result = {
                    "total": len(rows),
                    "issues": issues,
                    "applied": sum(r["applied"] for r in rows),
                    "unchanged": sum(r["unchanged"] for r in rows),
                }
            finally:
                conn.execute(
                    schedule.update().values(
                        status=status,
                        finished_at=sa.func.now(),
                        result=result,
                    )
                )
                conn.commit()
            return True
        finally:
            conn.rollback()
            conn.execute(sa.select(sa.func.pg_advisory_unlock(BATCH_LOCK)))
            conn.commit()
