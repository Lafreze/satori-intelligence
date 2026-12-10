from datetime import UTC, date, datetime, timedelta

import sqlalchemy as sa
from pydantic import BaseModel

from satori import db


class SourceQuality(BaseModel):
    source: str
    completed: int
    partial: int
    failed: int
    first_run: datetime
    last_run: datetime


class Volume(BaseModel):
    day: date
    source: str
    count: int


class Analytics(BaseModel):
    since: date
    until: date
    sources: list[SourceQuality]
    daily: list[Volume]


def report(engine: sa.Engine, days: int) -> Analytics:
    today = datetime.now(UTC).date()
    start = today - timedelta(days=days - 1)
    midnight = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    r = db.runs.c
    d = db.documents.c
    day = sa.cast(sa.func.timezone("UTC", d.published_at), sa.Date).label("day")
    quality = (
        sa.select(
            r.source,
            *(
                sa.func.count().filter(r.status == status).label(status)
                for status in ("completed", "partial", "failed")
            ),
            sa.func.min(r.started_at).label("first_run"),
            sa.func.max(r.started_at).label("last_run"),
        )
        .where(
            r.started_at >= midnight,
            r.status != "running",
            r.replay_of.is_(None),
            r.request_url.startswith("https://"),
        )
        .group_by(r.source)
        .order_by(r.source)
    )
    volumes = (
        sa.select(day, d.source, sa.func.count().label("count"))
        .where(
            d.published_at >= midnight, d.published_at < midnight + timedelta(days=days)
        )
        .group_by(day, d.source)
        .order_by(day, d.source)
    )
    with engine.connect() as conn:
        return Analytics(
            since=start,
            until=today,
            sources=[SourceQuality(**row) for row in conn.execute(quality).mappings()],
            daily=[Volume(**row) for row in conn.execute(volumes).mappings()],
        )


def observed_coverage(engine, today):
    """Count UTC days with recorded routine fetches in a complete 30-day window."""
    end = datetime.combine(today, datetime.min.time(), tzinfo=UTC)
    start = end - timedelta(days=30)
    r = db.runs.c
    day = sa.cast(sa.func.timezone("UTC", r.started_at), sa.Date)
    with engine.connect() as conn:
        rows = conn.execute(
            sa.select(
                r.source,
                sa.func.count(sa.distinct(day)).label("days"),
                sa.func.count().filter(r.status == "completed").label("completed"),
                sa.func.count().label("requests"),
            )
            .where(
                r.started_at >= start,
                r.started_at < end,
                r.status.in_(["completed", "failed", "partial"]),
                r.replay_of.is_(None),
                r.request_url.startswith("https://"),
                ~r.request_url.contains("sortBy=submittedDate"),
            )
            .group_by(r.source)
        ).mappings()
        return {
            "start": start.date(),
            "until": today - timedelta(days=1),
            "sources": [dict(row) for row in rows],
        }
