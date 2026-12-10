import asyncio
from datetime import UTC, datetime
from threading import BoundedSemaphore
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.claim_checks import finding_verdict
from satori.reports import configured_model
from satori.research import (
    TERMINAL,
    Event,
    Interrupted,
    Project,
    Report,
    ResearchRequest,
    create,
    transition,
)
from satori.retrieval import Mode, Ranking, Scope, rank

router = APIRouter(prefix="/api/v1")


search_slots = BoundedSemaphore(4)


class RankedQuery(Scope):
    public_view: bool = False
    q: Annotated[str, Query(min_length=1, max_length=500)]
    limit: Annotated[int, Query(ge=1, le=50)] = 10
    mode: Mode = "hybrid"


@router.get("/search/ranked")
def ranked(params: Annotated[RankedQuery, Query()]) -> Ranking:
    if not search_slots.acquire(blocking=False):
        raise HTTPException(429, "Search is busy", headers={"Retry-After": "2"})
    try:
        return rank(
            db.engine(), params.q, params, params.limit, params.mode, params.public_view
        )
    finally:
        search_slots.release()


@router.get("/research/config")
def config() -> dict[str, str | None]:
    return {"synthesis_model": configured_model()}


@router.post("/research", status_code=202)
def submit(request: ResearchRequest) -> Project:
    try:
        return create(db.engine(), request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/research")
def projects() -> list[Project]:
    fields = [db.projects.c[key] for key in Project.model_fields if key != "has_report"]
    fields.append(db.projects.c.report.is_not(None).label("has_report"))
    with db.engine().connect() as conn:
        rows = conn.execute(
            sa.select(*fields).order_by(db.projects.c.id.desc()).limit(100)
        ).mappings()
        return [Project(**row) for row in rows]


def lookup(project_id: int):
    with db.engine().connect() as conn:
        row = (
            conn.execute(sa.select(db.projects).where(db.projects.c.id == project_id))
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Research project not found")
    return row


@router.get("/research/{project_id}")
def project(project_id: int) -> Project:
    row = lookup(project_id)
    return Project(**row, has_report=row["report"] is not None)


@router.get("/research/{project_id}/report")
def report(project_id: int) -> Report:
    row = lookup(project_id)
    if row["report"] is None or row["status"] not in TERMINAL:
        raise HTTPException(409, "No finished report available")
    saved = Report(**row["report"])
    if saved.findings and not saved.finding_checks:
        saved.finding_checks = [
            finding_verdict(f, saved.evidence, saved.comparison, saved.table_evidence)
            for f in saved.findings
        ]
    return saved


@router.post("/research/{project_id}/cancel")
def cancel(project_id: int) -> Project:
    lookup(project_id)
    try:
        transition(db.engine(), project_id, "Cancelled", "Cancelled by workspace user.")
    except Interrupted:
        pass
    return project(project_id)


def history(project_id: int, after: int) -> list[Event]:
    with db.engine().connect() as conn:
        rows = conn.execute(
            sa.select(db.events)
            .where(db.events.c.project_id == project_id, db.events.c.id > after)
            .order_by(db.events.c.id)
        ).mappings()
        return [Event(**row) for row in rows]


@router.get("/research/{project_id}/timeline")
def timeline(project_id: int) -> list[Event]:
    lookup(project_id)
    return history(project_id, 0)


@router.get("/research/{project_id}/events")
async def events(
    project_id: int, request: Request, after: int = 0
) -> StreamingResponse:
    initial = await asyncio.to_thread(lookup, project_id)
    try:
        cursor = max(after, int(request.headers.get("last-event-id", "0")))
    except ValueError as exc:
        raise HTTPException(422, "Invalid event cursor") from exc

    async def stream():
        nonlocal cursor
        while not await request.is_disconnected():
            batch = await asyncio.to_thread(history, project_id, cursor)
            for event in batch:
                cursor = event.id
                yield f"id: {cursor}\ndata: {event.model_dump_json()}\n\n"
                if event.status in TERMINAL:
                    return
            if initial["status"] in TERMINAL:
                return
            yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class FindingReview(BaseModel):
    verdict: Literal["Supported", "Partly supported", "Insufficient evidence"]
    note: str = Field(max_length=2000)


@router.get("/research/{project_id}/reviews")
def reviews(project_id: int):
    lookup(project_id)
    with db.engine().connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                sa.select(db.finding_reviews).where(
                    db.finding_reviews.c.project_id == project_id
                )
            ).mappings()
        ]


@router.put("/research/{project_id}/reviews/{finding}")
def review(project_id: int, finding: int, data: FindingReview):
    result = report(project_id)
    if not 0 <= finding < len(result.findings):
        raise HTTPException(404, "Finding not found")
    values = dict(
        project_id=project_id,
        finding=finding,
        **data.model_dump(),
        reviewed_at=datetime.now(UTC),
    )
    with db.engine().begin() as conn:
        conn.execute(
            insert(db.finding_reviews)
            .values(**values)
            .on_conflict_do_update(
                index_elements=["project_id", "finding"], set_=values
            )
        )
    return values
