from datetime import UTC, datetime, timedelta
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query

from satori import db
from satori.watchtower import Definition, next_slot

router = APIRouter(prefix="/api/v1/watchtower")
w, r = db.watches.c, db.watch_reports.c


def selection(public_only):
    return (
        sa.select(db.watches).where(w.public) if public_only else sa.select(db.watches)
    )


@router.get("")
def watches(public_only: bool = False):
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                selection(public_only).order_by(w.name, w.id)
            ).mappings()
        ]


@router.get("/{watch_id}")
def detail(
    watch_id: int,
    public_only: bool = False,
    alerts_only: bool = False,
    before: int | None = Query(None, ge=1),
):
    with db.engine().connect() as conn:
        watch = (
            conn.execute(selection(public_only).where(w.id == watch_id))
            .mappings()
            .first()
        )
        if not watch:
            raise HTTPException(404, "Topic not found")
        query = sa.select(db.watch_reports).where(r.watch_id == watch_id)
        if alerts_only:
            query = query.where(r.alert)
        if before:
            query = query.where(r.id < before)
        rows = list(conn.execute(query.order_by(r.id.desc()).limit(11)).mappings())
        return dict(
            watch,
            reports=[dict(row) for row in rows[:10]],
            older=rows[9].id if len(rows) > 10 else None,
        )


@router.post("", status_code=201)
def add(data: Definition):
    now = datetime.now(UTC)
    with db.engine().begin() as conn:
        return {
            "id": conn.scalar(
                db.watches.insert()
                .values(
                    name=data.name,
                    public=data.public,
                    settings=data.settings.model_dump(),
                    tracking_since=now - timedelta(days=7),
                    next_run=now,
                )
                .returning(w.id)
            )
        }


@router.put("/{watch_id}")
def edit(watch_id: int, data: Definition):
    with db.engine().begin() as conn:
        if not conn.execute(
            db.watches.update()
            .where(w.id == watch_id)
            .values(
                name=data.name,
                public=data.public,
                settings=data.settings.model_dump(),
                next_run=sa.case(
                    (w.next_run <= sa.func.now(), w.next_run),
                    else_=next_slot(data.settings, datetime.now(UTC)),
                ),
            )
        ).rowcount:
            raise HTTPException(404, "Topic not found")
    return {"id": watch_id}


@router.post("/{watch_id}/{action}")
def control(watch_id: int, action: Literal["pause", "resume", "run"]):
    with db.engine().begin() as conn:
        query = db.watches.update().where(w.id == watch_id)
        if action == "run":
            query = query.where(w.active)
        values = (
            {"active": False}
            if action == "pause"
            else {"active": True, "next_run": datetime.now(UTC)}
        )
        if not conn.execute(query.values(**values)).rowcount:
            raise HTTPException(409, "Topic is unavailable")
    return {"id": watch_id}
