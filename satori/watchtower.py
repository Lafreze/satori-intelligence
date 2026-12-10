"""Recurring research updates on observed document revisions, scheduled in Japan time."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.dialects.postgresql import insert

from satori import db
from satori.artifact_events import developments
from satori.embeddings import MODEL, encoder
from satori.schemas import Source

JST = ZoneInfo("Asia/Tokyo")
Term = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class Settings(BaseModel):
    keywords: list[Term] = Field(min_length=1, max_length=12)
    sources: list[Source] = Field(min_length=1, max_length=3)
    semantic: bool = False
    threshold: float = Field(default=0.65, ge=0.45, le=0.95)
    cadence: Literal["daily", "weekly"] = "weekly"
    weekday: int = Field(default=2, ge=0, le=6)
    clock: str = Field(default="12:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    language: Literal["en", "zh", "ja"] = "en"
    template: Literal["brief", "changelog"] = "brief"
    limit: int = Field(default=10, ge=1, le=30)
    alert_min: int = Field(default=1, ge=0, le=30)


class Definition(BaseModel):
    name: Term
    settings: Settings
    public: bool = False


def next_slot(settings: Settings, now: datetime) -> datetime:
    local = now.astimezone(JST)
    hour, minute = map(int, settings.clock.split(":"))
    slot = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if settings.cadence == "weekly":
        slot += timedelta(days=(settings.weekday - slot.weekday()) % 7)
    if slot <= local:
        slot += timedelta(days=7 if settings.cadence == "weekly" else 1)
    return slot.astimezone(UTC)


def changes(conn, watch, settings):
    d, e, seen = db.documents.c, db.embeddings.c, db.watch_seen.c
    previous = sa.and_(seen.watch_id == watch.id, seen.document_id == d.id)
    tables = db.documents.outerjoin(db.watch_seen, previous).join(
        db.runs, db.runs.c.id == d.run_id
    )
    matches = [
        sa.or_(
            d.title.icontains(k, autoescape=True),
            d.abstract.icontains(k, autoescape=True),
        )
        for k in settings.keywords
    ]
    if settings.semantic:
        tables = tables.outerjoin(
            db.embeddings,
            sa.and_(e.document_id == d.id, e.model == MODEL, e.run_id == d.run_id),
        )
        vector = encoder().encode([" ".join(settings.keywords)])[0]
        if vector.any():
            matches.append(
                e.embedding.cosine_distance(vector) <= 1 - settings.threshold
            )
    return conn.execute(
        sa.select(
            d.id,
            d.title,
            d.source,
            d.external_id,
            d.version,
            d.abstract,
            d.canonical_url,
            d.updated_at,
            d.attributes,
            d.run_id,
            db.runs.c.raw_sha256,
            seen.snapshot,
            sa.func.count().over().label("total"),
        )
        .select_from(tables)
        .where(
            d.source.in_(settings.sources),
            d.ingested_at >= watch.tracking_since,
            seen.run_id.is_distinct_from(d.run_id),
            sa.or_(*matches),
        )
        .order_by(d.updated_at.desc(), d.id)
        .limit(settings.limit)
    ).all()


def run_due(engine: sa.Engine, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    with engine.begin() as conn:
        watch = conn.execute(
            sa.select(db.watches)
            .where(db.watches.c.active, db.watches.c.next_run <= now)
            .order_by(db.watches.c.next_run, db.watches.c.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if not watch:
            return False
        settings = Settings.model_validate(watch.settings)
        try:
            with conn.begin_nested():
                updates, total_updates = developments(conn, watch, settings, now)
                rows = changes(conn, watch, settings)
                record_count = rows[0].total if rows else 0
                rows = rows[: settings.limit - len(updates)]
        except Exception:
            logging.exception(
                "Watchtower topic %s will retry in five minutes", watch.id
            )
            conn.execute(
                db.watches.update()
                .where(db.watches.c.id == watch.id)
                .values(next_run=now + timedelta(minutes=5))
            )
            return True
        items = []
        for row in rows:
            snapshot = {
                "title": row.title,
                "version": row.version,
                "updated_at": row.updated_at.isoformat(),
                "excerpt": row.abstract[:600],
                "metrics": {
                    k: row.attributes[k]
                    for k in ("stars", "forks", "open_issues")
                    if k in row.attributes
                },
            }
            items.append(
                dict(
                    snapshot,
                    previous=row.snapshot,
                    document_id=row.id,
                    source=row.source,
                    external_id=row.external_id,
                    url=row.canonical_url,
                    run_id=row.run_id,
                    checksum=row.raw_sha256,
                )
            )
            stmt = insert(db.watch_seen).values(
                watch_id=watch.id,
                document_id=row.id,
                run_id=row.run_id,
                snapshot=snapshot,
            )
            conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=["watch_id", "document_id"],
                    set_={"run_id": row.run_id, "snapshot": snapshot},
                )
            )
        new = sum(item["previous"] is None for item in items)
        updated = len(items) - new
        summary = {
            "en": f"{new} new records · {updated} updated records",
            "zh": f"新增 {new} 条记录，更新 {updated} 条记录",
            "ja": f"新規 {new} 件・更新 {updated} 件",
        }[settings.language]
        if updates:
            conn.execute(
                db.watch_link_seen.insert(),
                [{"watch_id": watch.id, "event_key": v["key"]} for v in updates],
            )
            summary += {
                "en": f" · {len(updates)} research developments",
                "zh": f"，研究进展 {len(updates)} 条",
                "ja": f"・研究の進展 {len(updates)} 件",
            }[settings.language]
        conn.execute(
            db.watch_reports.insert().values(
                watch_id=watch.id,
                created_at=now,
                summary=summary,
                items=items,
                developments=updates,
                remaining=record_count - len(items) + total_updates - len(updates),
                template=settings.template,
                alert=bool(
                    settings.alert_min
                    and len(items) + len(updates) >= settings.alert_min
                ),
            )
        )
        conn.execute(
            db.watches.update()
            .where(db.watches.c.id == watch.id)
            .values(next_run=next_slot(settings, now))
        )
        return True
